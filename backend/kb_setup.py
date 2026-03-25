import os
import json
import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

def setup_knowledge_base():
    """Initializes ChromaDB with the ticket knowledge base."""
    load_dotenv()
    CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    
    # Initialize ChromaDB
    chroma_client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    embed_fn = embedding_functions.DefaultEmbeddingFunction()
    
    # Create or get collection
    collection = chroma_client.get_or_create_collection(
        name="ticket_knowledge_base", 
        embedding_function=embed_fn
    )
    
    # Load knowledge base data
    kb_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "knowledge_base.json")
    
    try:
        with open(kb_path, "r", encoding="utf-8") as f:
            kb_data = json.load(f)
    except FileNotFoundError:
        print(f"Warning: {kb_path} not found. Knowledge base not populated.")
        return
        
    # Check if we already have data
    if collection.count() > 0:
        print(f"Knowledge base already initialized with {collection.count()} documents.")
        return
        
    documents = []
    metadatas = []
    ids = []
    
    for item in kb_data:
        # We index a combination of the question and keywords for better RAG retrieval
        keywords_str = ", ".join(item.get("keywords", []))
        search_text = f"{item['question']} {keywords_str}"
        
        documents.append(search_text)
        metadatas.append({
            "category": item["category"],
            "answer": item["answer"],
            "question": item["question"]
        })
        ids.append(item["id"])
        
    if documents:
        collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
        print(f"Successfully added {len(documents)} documents to the knowledge base.")

if __name__ == "__main__":
    setup_knowledge_base()
    
    # Test query
    client = chromadb.PersistentClient(path=os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))
    col = client.get_collection(name="ticket_knowledge_base")
    res = col.query(query_texts=["forgot my password"], n_results=1)
    print("\nTest Query 'forgot my password' Results:")
    print(res["metadatas"][0][0]["answer"] if res["metadatas"] else "No results found.")

def add_to_knowledge_base(item: dict):
    """Adds a single item to the JSON storage and ChromaDB."""
    kb_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "knowledge_base.json")
    
    # 1. Update JSON file
    try:
        if os.path.exists(kb_path):
            with open(kb_path, "r", encoding="utf-8") as f:
                kb_data = json.load(f)
        else:
            kb_data = []
            
        # Check for duplicates or generate ID
        item_id = item.get("id", str(len(kb_data) + 1))
        item["id"] = item_id
        kb_data.append(item)
        
        with open(kb_path, "w", encoding="utf-8") as f:
            json.dump(kb_data, f, indent=4)
    except Exception as e:
        print(f"Error updating KB JSON: {e}")
        return False

    # 2. Update ChromaDB
    try:
        CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
        chroma_client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
        embed_fn = embedding_functions.DefaultEmbeddingFunction()
        collection = chroma_client.get_or_create_collection(
            name="ticket_knowledge_base", 
            embedding_function=embed_fn
        )
        
        keywords_str = ", ".join(item.get("keywords", []))
        search_text = f"{item['question']} {keywords_str}"
        
        collection.add(
            documents=[search_text],
            metadatas=[{
                "category": item["category"],
                "answer": item["answer"],
                "question": item["question"]
            }],
            ids=[item_id]
        )
        return True
    except Exception as e:
        print(f"Error updating ChromaDB: {e}")
        return False
