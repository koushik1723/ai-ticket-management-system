import os
import json
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
import chromadb
from chromadb.utils import embedding_functions

# Load environment variables
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "llama-3.3-70b-versatile") # default fallback
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.98"))

# Initialize ChatGroq LLM
llm = ChatGroq(
    groq_api_key=GROQ_API_KEY,
    model_name=LLM_MODEL_NAME,
    temperature=0.1  # Low temp for structured JSON outputs
)

# Initialize ChromaDB
chroma_client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
# We will use the default SentenceTransformer embedding function
embed_fn = embedding_functions.DefaultEmbeddingFunction()

def get_chroma_collection():
    """Helper to safely get or create the collection."""
    try:
        return chroma_client.get_collection(
            name="ticket_knowledge_base", 
            embedding_function=embed_fn
        )
    except Exception:
        # If it doesn't exist yet, return None gracefully
        return None

def parse_json_safely(output_str: str) -> dict:
    """Helper to strip markdown blocks and parse JSON."""
    try:
        cleaned = output_str.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        return json.loads(cleaned.strip())
    except Exception as e:
        print(f"JSON Parse Error: {e}")
        return {}

# ---------------------------------------------------------
# PRE-AGENT RAG CHECK: Exact Match
# ---------------------------------------------------------
def check_exact_match(description: str) -> dict:
    """Check if the exact/near-exact issue already exists in ChromaDB."""
    try:
        collection = get_chroma_collection()
        if not collection:
            return {"found": False, "answer": "", "confidence": 0.0}
            
        results = collection.query(
            query_texts=[description],
            n_results=1
        )
        
        if results['distances'] and len(results['distances'][0]) > 0:
            distance = results['distances'][0][0]
            # ChromaDB default L2 distance: 0 is identical, higher = more different
            
            if distance < 0.3:
                doc_metadata = results['metadatas'][0][0]
                # Convert L2 distance to confidence: lower distance = higher confidence
                confidence = max(0.0, 1.0 - (distance / 0.3))
                return {
                    "found": True, 
                    "answer": doc_metadata.get("answer", "No answer found in metadata."), 
                    "confidence": confidence
                }
                
        return {"found": False, "answer": "", "confidence": 0.0}
    except Exception as e:
        print(f"Error in Pre-Agent RAG Check: {e}")
        return {"found": False, "answer": "", "confidence": 0.0}

# ---------------------------------------------------------
# AGENT 1: Ticket Analyzer
# ---------------------------------------------------------
def analyze_ticket(title: str, description: str) -> dict:
    """Categorizes the ticket."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an IT Helpdesk router. Analyze the ticket and classify it into EXACTLY ONE of these categories:
        ["IT Support", "HR", "Finance", "Software Bug", "Access Request"]
        
        Respond ONLY with a valid JSON object containing:
        "category": (string, one of the exact exact categories above),
        "reasoning": (string, a brief explanation of why)"""),
        ("user", "Title: {title}\nDescription: {description}")
    ])
    
    chain = prompt | llm | StrOutputParser()
    
    try:
        result = chain.invoke({"title": title, "description": description})
        parsed = parse_json_safely(result)
        # Fallback if category is invalid
        valid_categories = ["IT Support", "HR", "Finance", "Software Bug", "Access Request"]
        if parsed.get("category") not in valid_categories:
            parsed["category"] = "IT Support" # safe default
        return parsed
    except Exception as e:
        print(f"Error in Agent 1: {e}")
        return {"category": "IT Support", "reasoning": "Fallback due to error"}

# ---------------------------------------------------------
# AGENT 2: Priority Assessor
# ---------------------------------------------------------
def assess_priority(title: str, description: str, category: str) -> dict:
    """Evaluates the priority level."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", """Determine the urgency of this ticket. 
        Rules:
        High = system down, urgent deadline, or security issue.
        Medium = productivity blocked but workarounds exist.
        Low = general query, non-urgent request.
        
        Respond ONLY with a valid JSON object containing:
        "priority": (string, EXACTLY one of: "Low", "Medium", "High"),
        "reasoning": (string, a brief explanation)"""),
        ("user", "Category: {category}\nTitle: {title}\nDescription: {description}")
    ])
    
    chain = prompt | llm | StrOutputParser()
    
    try:
        result = chain.invoke({"title": title, "description": description, "category": category})
        parsed = parse_json_safely(result)
        valid_priorities = ["Low", "Medium", "High"]
        if parsed.get("priority") not in valid_priorities:
            parsed["priority"] = "Medium" # safe default
        return parsed
    except Exception as e:
        print(f"Error in Agent 2: {e}")
        return {"priority": "Medium", "reasoning": "Fallback due to error"}

# ---------------------------------------------------------
# AGENT 3: Solution Finder (RAG Agent)
# ---------------------------------------------------------
def find_solution(title: str, description: str, category: str) -> dict:
    """Queries KB and attempts to solve the ticket."""
    try:
        collection = get_chroma_collection()
        context_docs = []
        if collection:
            results = collection.query(
                query_texts=[f"{title} {description}"],
                n_results=3,
                where={"category": category} # filter by category
            )
            if results['documents'] and len(results['documents'][0]) > 0:
                for i in range(len(results['documents'][0])):
                    ans = results['metadatas'][0][i].get("answer", "")
                    context_docs.append(f"Related Issue {i+1}:\n{results['documents'][0][i]}\nSolution:\n{ans}")
        
        context_str = "\n\n".join(context_docs) if context_docs else "No relevant knowledge base articles found."
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert support agent. Using the provided Knowledge Base context, attempt to solve the user's issue.
            
            Evaluate if the context actually solves the issue:
            - If YES: provide the step-by-step solution, set "found": true, and "confidence": > 0.8
            - If NO (or context is empty): set "found": false, "confidence": < 0.5, and "solution": null
            
            Respond ONLY with a valid JSON object:
            {{"found": (boolean), "solution": (string or null), "confidence": (float 0.0 to 1.0)}}"""),
            ("user", "Ticket Title: {title}\nTicket Description: {description}\n\nKnowledge Base Context:\n{context}")
        ])
        
        chain = prompt | llm | StrOutputParser()
        result = chain.invoke({"title": title, "description": description, "context": context_str})
        parsed = parse_json_safely(result)
        
        found = parsed.get("found", False)
        confidence = parsed.get("confidence", 0.0)
        
        # Trust the LLM's 'found' boolean
        if not found:
            confidence = 0.0
            
        return {"solution": parsed.get("solution"), "confidence": float(confidence), "found": bool(found)}
    except Exception as e:
        print(f"Error in Agent 3: {e}")
        return {"solution": None, "confidence": 0.0, "found": False}

# ---------------------------------------------------------
# AGENT 4: Auto-Responder
# ---------------------------------------------------------
def generate_auto_response(ticket_data: dict, solution: str) -> dict:
    """Formats the final response when a solution is found."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are the final step in an AI support pipeline. Your job is to format the given solution into a polite, professional reply to the user.
        
        Respond ONLY with a valid JSON object:
        {{"response": (string), "status": "resolved"}}"""),
        ("user", "User Name: {name}\nRaw Solution to format:\n{solution}")
    ])
    
    chain = prompt | llm | StrOutputParser()
    
    try:
        result = chain.invoke({"name": ticket_data.get("submitter_name", "User"), "solution": solution})
        parsed = parse_json_safely(result)
        return {
            "response": parsed.get("response", solution),
            "status": "resolved"
        }
    except Exception as e:
        print(f"Error in Agent 4: {e}")
        return {"response": f"Hello {ticket_data.get('submitter_name', 'User')},\n\n{solution}", "status": "resolved"}

# ---------------------------------------------------------
# AGENT 5: Escalation Router
# ---------------------------------------------------------
def escalate_ticket(ticket_data: dict, category: str) -> dict:
    """Routes the ticket to a human when AI fails."""
    
    department_map = {
        "IT Support": "Tier 2 IT Helpdesk",
        "HR": "Human Resources Gen 1",
        "Finance": "Accounts Payable / Finance Ops",
        "Software Bug": "Tier 3 Engineering",
        "Access Request": "Identity & Access Management (IAM)"
    }
    
    dept = department_map.get(category, "General Support")
    user_name = ticket_data.get("submitter_name", "User")
    
    response = (
        f"Hello {user_name},\n\n"
        f"Thank you for your request. Our AI assistant was unable to confidently resolve your issue automatically. "
        f"We have escalated your ticket to the {dept} team for manual review.\n\n"
        f"A human agent will be in contact with you shortly."
    )
    
    return {
        "department": dept,
        "status": "escalated",
        "response": response
    }


# ---------------------------------------------------------
# AGENT 6: Sentiment Analyzer
# ---------------------------------------------------------

def analyze_sentiment(text: str) -> dict:
    """Analyzes sentiment and returns a JSON-like dict with score/label."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a sentiment analyzer. Return ONLY valid JSON, no markdown, no explanation."),
        ("user", "Analyze the emotional tone of this support message. Return JSON with exactly these keys: score (float 0.0 to 1.0), label (one of: positive, neutral, frustrated, angry). Message: {text}")
    ])

    chain = prompt | llm | StrOutputParser()

    try:
        result = chain.invoke({"text": text})
        parsed = json.loads(result)
        return parsed
    except Exception:
        return {"score": 0.3, "label": "neutral"}


# ---------------------------------------------------------
# AGENT 7: Chat Response Generator
# ---------------------------------------------------------

def ai_chat_response(ticket_id: str, user_message: str, chat_history: list, ticket_context: dict) -> str:
    """Generates a response for a conversational ticket context."""
    history_lines = []
    for msg in chat_history:
        role = msg.get("sender_role", "user")
        content = msg.get("content", "")
        history_lines.append(f"[{role}]: {content}\n")
    history = "".join(history_lines)

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful AI support agent. Be concise and practical."),
        (
            "user",
            "Ticket category: {category}. Priority: {priority}. Original issue: {description}. Previous solution: {ai_response}. "
            "Conversation so far:\n{history}\nUser says: {user_message}\n\nProvide a helpful reply. If unsure, say so and suggest escalation."
        )
    ])

    chain = prompt | llm | StrOutputParser()

    try:
        response = chain.invoke({
            "category": ticket_context.get("category", ""),
            "priority": ticket_context.get("priority", ""),
            "description": ticket_context.get("description", ""),
            "ai_response": ticket_context.get("ai_response", ""),
            "history": history,
            "user_message": user_message,
        })
        return response
    except Exception:
        return "I'm having trouble processing your request right now. A human agent will assist you shortly."


def generate_greeting_message(ticket_context: dict, user_name: str) -> str:
    first_name = user_name.split()[0] if user_name else "there"
    prompt = f"""You are a helpful AI support agent greeting a user who just opened their support ticket chat.
User name: {first_name}
Ticket title: {ticket_context.get('title')}
Category: {ticket_context.get('category')}
Priority: {ticket_context.get('priority')}
Current status: {ticket_context.get('status')}
Write a SHORT warm greeting (max 3 sentences): address by first name, confirm you can see their issue, tell them the status, invite follow-up questions."""
    try:
        response = llm.invoke(prompt)
        return response.content.strip()
    except:
        return f"Hi {first_name}! I can see your ticket about '{ticket_context.get('title')}'. I'm here to help — feel free to ask any follow-up questions."


def generate_followup_message(ticket_context: dict) -> str:
    prompt = f"""You are a support agent following up on an open ticket.
Ticket: {ticket_context.get('title')}
Category: {ticket_context.get('category')}
Write a SHORT friendly follow-up (max 2 sentences) asking if the issue is resolved. Ask them to reply YES if fixed or NO if still having issues."""
    try:
        response = llm.invoke(prompt)
        return response.content.strip()
    except:
        return "Hi! Just checking in — has your issue been resolved? Please reply YES if fixed or NO if you still need help."


def analyze_user_reply_intent(message: str) -> dict:
    prompt = f"""Analyze this support chat message and determine user intent.
Message: "{message}"
Return ONLY valid JSON with these exact keys:
{{"intent": "resolved" or "still_having_issue" or "needs_more_help" or "unclear", "sentiment": "positive" or "neutral" or "frustrated" or "angry", "confidence": 0.0 to 1.0}}"""
    try:
        response = llm.invoke(prompt)
        text = response.content.strip()
        if text.startswith("```"):
            text = text.split("```")[1].replace("json","").strip()
        return json.loads(text)
    except:
        return {"intent": "unclear", "sentiment": "neutral", "confidence": 0.5}


def detect_update_request(message: str) -> bool:
    keywords = ["update", "status", "any progress", "what's happening", "how long", "when will", "any news", "resolved yet", "done yet", "still working on", "checking in", "follow up"]
    if any(k in message.lower() for k in keywords):
        return True
    try:
        prompt = f"""Does this message ask for a status update on a support ticket? Message: "{message}" Reply ONLY YES or NO."""
        response = llm.invoke(prompt)
        return response.content.strip().upper() == "YES"
    except:
        return False


def generate_agent_ping_message(ticket_context: dict, user_name: str) -> str:
    return f"""ACTION REQUIRED: User '{user_name}' is asking for a status update.

Ticket: {ticket_context.get('title')}
Category: {ticket_context.get('category')}
Priority: {ticket_context.get('priority')}

Please provide a brief update. The user is waiting in the chat."""


def generate_waiting_message(agent_name: str) -> str:
    try:
        prompt = f"""Write a SHORT friendly message (max 2 sentences) telling a user that support agent '{agent_name}' has been notified and will respond shortly."""
        response = llm.invoke(prompt)
        return response.content.strip()
    except:
        return f"I've notified your support agent {agent_name} about your update request. They will respond to you shortly!"

def generate_agent_whisper(ticket_context: dict, user_message: str) -> dict:
    """Generates a private 'whisper' for the agent with suggestions and sentiment analysis."""
    try:
        # 1. Analyze Sentiment
        sentiment = analyze_sentiment(user_message)
        
        # 2. Find Solution from Knowledge Base
        kb_result = find_solution(
            ticket_context.get("title", ""),
            user_message,
            ticket_context.get("category", "IT Support")
        )
        
        # 3. Generate suggested reply and next steps
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an AI Co-pilot for a human support agent. 
            Analyze the user's message and the Knowledge Base (KB) solution if provided.
            
            Respond ONLY with a valid JSON object containing:
            "suggested_reply": (string, a concise draft the agent can use),
            "next_steps": (string, advice for the agent like 'Ask for logs' or 'Escalate to Engineering'),
            "confidence": (float 0.0 to 1.0)"""),
            ("user", "Ticket Title: {title}\nUser Message: {user_message}\nKB Solution: {kb_solution}")
        ])
        
        chain = prompt | llm | StrOutputParser()
        result_str = chain.invoke({
            "title": ticket_context.get('title'),
            "user_message": user_message,
            "kb_solution": kb_result.get('solution')
        })
        parsed = parse_json_safely(result_str)
        
        return {
            "sentiment": sentiment,
            "suggestion": parsed.get("suggested_reply"),
            "next_steps": parsed.get("next_steps"),
            "kb_found": kb_result.get("found", False),
            "confidence": parsed.get("confidence", 0.5)
        }
    except Exception as e:
        print(f"Whisper Error: {e}")
        return {
            "sentiment": {"label": "neutral", "score": 0.5},
            "suggestion": "I'm here to help — feel free to ask the user for more details.",
            "next_steps": "Awaiting agent interaction.",
            "kb_found": False
        }

def generate_kb_draft(ticket_context: dict, transcript: str) -> dict:
    """Generates a polished KB article draft from a ticket and its chat history."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Documentation Specialist. Your task is to transform a support ticket and its conversation transcript into a high-quality Knowledge Base article.
        
        Guidelines:
        1. Title/Question: Frame the core issue as a clear, searchable question.
        2. Answer: Provide a concise, step-by-step resolution based on the successful interaction in the transcript. Use professional and neutral tone.
        3. Category: Use the provided ticket category.
        4. Keywords: Suggest 3-5 keywords for indexing.
        
        Respond ONLY with a valid JSON object:
        {
            "question": (string),
            "answer": (string, markdown supported),
            "category": (string),
            "keywords": (list of strings)
        }"""),
        ("user", "Ticket Category: {category}\nTicket Title: {title}\nOriginal Problem: {description}\n\nTranscript:\n{transcript}")
    ])
    
    chain = prompt | llm | StrOutputParser()
    
    try:
        result = chain.invoke({
            "category": ticket_context.get('category'),
            "title": ticket_context.get('title'),
            "description": ticket_context.get('description'),
            "transcript": transcript
        })
        return parse_json_safely(result)
    except Exception as e:
        print(f"KB Draft Error: {e}")
        return {
            "question": ticket_context.get("title", "Support Issue"),
            "answer": "AI was unable to generate a summary. Please draft the solution manually.",
            "category": ticket_context.get("category", "General"),
            "keywords": []
        }
