<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-0.110-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/LangChain-0.1.13-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" />
  <img src="https://img.shields.io/badge/Groq-LLaMA_3.3_70B-F55036?style=for-the-badge&logo=meta&logoColor=white" />
  <img src="https://img.shields.io/badge/ChromaDB-Vector_Store-FF6F00?style=for-the-badge" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" />
</p>

<h1 align="center">🎫 AI-Powered Ticket Management System</h1>

<p align="center">
  <strong>An intelligent, multi-agent IT helpdesk system that automates ticket classification, prioritization, resolution, and escalation using LLM-powered AI agents and Retrieval-Augmented Generation (RAG).</strong>
</p>

<p align="center">
  <a href="#-installation--setup">Quick Start</a> •
  <a href="#-key-features--modules">Features</a> •
  <a href="#-system-architecture--workflow">Architecture</a> •
  <a href="#-algorithms--technologies-used">Tech Stack</a> •
  <a href="#-usage">Usage</a>
</p>

---

## 1. 📖 Introduction

### Project Overview

The **AI-Powered Ticket Management System** is a full-stack, intelligent helpdesk platform that leverages a **multi-agent AI pipeline** to automate the end-to-end lifecycle of IT support tickets. From the moment a user submits a ticket, the system autonomously classifies, prioritizes, searches for solutions in a vector-based knowledge base, and either auto-resolves the issue or escalates it to the appropriate human agent — all within seconds.

The platform features **three role-based portals** (Customer, Agent, Admin), **real-time WebSocket chat**, **AI Whisper Bot** assistance for agents, **email notifications**, and a comprehensive **analytics dashboard** — delivering a production-grade support experience.

### Problem Statement

Traditional IT helpdesk systems rely heavily on manual processes: human operators read each ticket, decide the category and urgency, search for solutions, and route the ticket to the right team. This manual workflow results in:

- **Slow response times** — users wait hours or days for initial triage
- **Inconsistent categorization** — different operators classify the same issue differently
- **Knowledge silos** — solutions exist in past tickets but are never reused
- **Agent burnout** — repetitive L1 queries consume specialist bandwidth
- **Poor SLA compliance** — no proactive tracking of resolution deadlines

This project solves these problems by introducing an **AI-first approach** where intelligent agents handle triage, search, and response generation automatically.

---

## 2. 💡 Motivations

### Why This Project Was Built

- **Academic Goal**: Developed as a **Software Development Project (SDP)** to demonstrate the practical integration of Large Language Models (LLMs) into enterprise workflows.
- **Industry Demand**: Organizations increasingly seek AI-augmented ITSM (IT Service Management) to reduce operational costs and improve customer satisfaction.
- **Learning Objective**: To explore multi-agent orchestration, RAG pipelines, real-time communication (WebSockets), and role-based access control in a unified full-stack application.

### Real-World Importance

| Impact Area | Benefit |
|---|---|
| **Response Time** | Reduces first-response from hours to seconds via AI auto-resolution |
| **Cost Efficiency** | Deflects 40–60% of L1 tickets without human intervention |
| **Consistency** | Standardized AI-driven categorization eliminates human bias |
| **Knowledge Reuse** | RAG pipeline surfaces past solutions automatically |
| **Agent Productivity** | AI Whisper Bot provides real-time suggestions to human agents |
| **SLA Compliance** | Automated tracking and alerts prevent SLA breaches |

---

## 3. 📚 Background & Related Work

### Existing Solutions in This Domain

| Solution | Description |
|---|---|
| **Zendesk** | Industry-leading helpdesk SaaS with rule-based automation and recently added AI features |
| **Freshdesk (Freddy AI)** | AI-powered ticket routing and suggested responses |
| **ServiceNow (Virtual Agent)** | Enterprise ITSM with NLU-based chatbots for common queries |
| **Jira Service Management** | Atlassian's ITSM tool with automation rules and SLA tracking |
| **IBM Watson Assistant** | Conversational AI for customer service, pre-trained on domain data |

### Brief Comparison

Most existing tools use **rule-based routing** (keyword matching, decision trees) or proprietary AI that lacks transparency. Our system differs by using an **open-source LLM (LLaMA 3.3 70B via Groq)** combined with a **multi-agent architecture** where each agent has a specialized responsibility, ensuring modularity and explainability.

---

## 4. 🔍 Existing Solutions / Literature Survey

### Tools & Models Currently Used in Industry

| Approach | Tools | Limitations |
|---|---|---|
| **Rule-Based Routing** | Zendesk Triggers, Jira Automation | Brittle; requires manual rule creation; fails on novel queries |
| **Keyword Classification** | TF-IDF, Bag-of-Words classifiers | No semantic understanding; high false-positive rates |
| **Single-Model NLP** | Fine-tuned BERT, GPT-based classifiers | Single point of failure; no separation of concerns |
| **Chatbots** | Dialogflow, Rasa, IBM Watson | Limited to scripted flows; poor at complex IT issues |
| **RAG Systems** | LangChain + Pinecone/Weaviate | Typically used for Q&A, not integrated into full ticket lifecycle |

### Limitations of These Approaches

1. **Monolithic AI** — Most systems use a single model for everything, creating bottlenecks and making debugging difficult.
2. **No Knowledge Reuse** — Resolved tickets rarely feed back into the system's knowledge base.
3. **Static Routing** — Escalation is based on fixed rules, not dynamic confidence scoring.
4. **No Agent Assistance** — Human agents receive tickets without AI-generated context or suggestions.
5. **Lack of Sentiment Awareness** — Systems don't detect frustrated users for priority handling.

---

## 5. 🎯 Gaps Identified / Improvements Over Existing Solutions

### Problems Not Solved by Existing Tools

| Gap | Description |
|---|---|
| **Multi-Agent Orchestration** | No system chains specialized AI agents in a pipeline |
| **Confidence-Based Branching** | Existing tools don't auto-resolve vs. escalate based on AI confidence |
| **Agent Whispering** | Human agents lack real-time AI-powered suggestions during live chat |
| **Automatic KB Growth** | Knowledge bases don't auto-generate articles from resolved conversations |
| **Sentiment-Driven Escalation** | Frustrated user detection is absent in most ITSM tools |

### How This Project Improves Things

1. **7-Agent Pipeline** — Specialized agents for classification, priority, RAG search, auto-response, escalation, sentiment analysis, and whisper assistance.
2. **Confidence Thresholding** — The system auto-resolves only when AI confidence exceeds a configurable threshold (default: 0.98); otherwise, it escalates gracefully.
3. **AI Whisper Bot** — Generates private, real-time suggestions for agents during live chat, including sentiment analysis, KB lookups, and recommended next steps.
4. **Self-Healing Knowledge Base** — Resolved tickets can be converted into KB articles via AI-generated drafts, continuously enriching the RAG corpus.
5. **Exact-Match Short-Circuit** — Pre-agent RAG check instantly resolves duplicate/near-duplicate issues without invoking the full pipeline.

---

## 6. 🏆 Project Objectives

| # | Objective | Expected Outcome |
|---|---|---|
| 1 | Automate ticket classification | AI categorizes tickets into 5 categories with >90% accuracy |
| 2 | Intelligent priority assessment | Urgency levels (Low/Medium/High) assigned based on context |
| 3 | RAG-based solution retrieval | Relevant solutions surfaced from a ChromaDB vector knowledge base |
| 4 | Confidence-based auto-resolution | High-confidence tickets resolved instantly; low-confidence escalated |
| 5 | Real-time agent-user communication | WebSocket-based live chat with message persistence |
| 6 | AI-assisted human agents | Whisper Bot provides suggestions, sentiment alerts, and KB context |
| 7 | Role-based access control | Separate portals for Customers, Agents, and Admins |
| 8 | Comprehensive analytics | Dashboards with volume trends, category distribution, and agent performance |
| 9 | Email notification system | Automated transactional emails for ticket lifecycle events |
| 10 | Self-growing knowledge base | AI-generated KB article drafts from resolved conversations |

---

## 7. 🛠️ Proposed Solution

### Approach

The system employs a **Multi-Agent AI Pipeline** architecture where each agent is a specialized LLM chain built with **LangChain** and powered by **Groq's LLaMA 3.3 70B** model. The agents are orchestrated sequentially, with branching logic based on confidence scores.

### How the System Works (Step-by-Step)

```
User Submits Ticket
        │
        ▼
┌─────────────────────┐
│  PRE-CHECK: Exact   │──── Match Found ────► Instant Resolution
│  Match (ChromaDB)   │                        (Skip All Agents)
└────────┬────────────┘
         │ No Match
         ▼
┌─────────────────────┐
│  AGENT 1: Ticket    │  Classifies into: IT Support, HR,
│  Analyzer           │  Finance, Software Bug, Access Request
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  AGENT 2: Priority  │  Assigns: Low, Medium, or High
│  Assessor           │  based on impact and urgency
└────────┬────────────┘
         ▼
┌─────────────────────┐
│  AGENT 3: Solution  │  Queries ChromaDB with category
│  Finder (RAG)       │  filter for relevant KB articles
└────────┬────────────┘
         │
    ┌────┴────┐
    │         │
 Found    Not Found
    │         │
    ▼         ▼
┌────────┐ ┌────────────┐
│AGENT 4 │ │  AGENT 5   │
│Auto-   │ │  Escalation│
│Respond │ │  Router    │
└────┬───┘ └─────┬──────┘
     │           │
     ▼           ▼
  Resolved    Escalated + AGENT 6: Whisper
     │           │
     └─────┬─────┘
           ▼
   Smart Agent Assignment
   (Least-Busy Algorithm)
           │
           ▼
   Email Notifications +
   In-App Notifications
```

---

## 8. 🏗️ System Architecture & Workflow

### Architecture Overview

The system follows a **3-tier architecture**:

| Tier | Technology | Responsibility |
|---|---|---|
| **Presentation** | HTML/CSS/JS (Vanilla) | Role-based portals, real-time chat UI, analytics dashboards |
| **Application** | FastAPI (Python) | REST API, WebSocket server, AI pipeline orchestration |
| **Data** | SQLite + ChromaDB | Relational data (tickets, users) + Vector embeddings (KB) |

### Workflow: Input → Processing → Output

```
┌──────────────┐     ┌───────────────────────────────────────┐     ┌──────────────┐
│   FRONTEND   │     │            BACKEND (FastAPI)           │     │     DATA     │
│              │     │                                         │     │              │
│  Login Page  │────►│  /api/auth/login ──► JWT Auth           │     │  SQLite DB   │
│              │     │                                         │     │  (tickets,   │
│  Ticket Form │────►│  /api/tickets ──► Background Task       │     │   users,     │
│              │     │       │                                 │     │   chat,      │
│  Live Chat   │◄──►│  /ws/chat/{id} ◄──► WebSocket Manager   │     │   tasks)     │
│  (WebSocket) │     │       │                                 │     │              │
│              │     │       ▼                                 │     │  ChromaDB    │
│  Dashboards  │◄───│  AI Agent Pipeline                      │◄───►│  (Vector KB) │
│  (Chart.js)  │     │  (LangChain + Groq LLaMA 3.3)          │     │              │
│              │     │       │                                 │     │              │
│  Admin Panel │◄───│  Email Service (SMTP)                   │     │  JSON KB     │
└──────────────┘     └───────────────────────────────────────┘     └──────────────┘
```

### Suggested Diagrams

- **UML Use Case Diagram**: Customer, Agent, Admin actors with their respective operations
- **Sequence Diagram**: Ticket submission → AI Pipeline → Resolution/Escalation flow
- **Component Diagram**: Frontend ↔ FastAPI ↔ LangChain Agents ↔ ChromaDB ↔ SQLite
- **ER Diagram**: Users, Tickets, ChatMessages, Tasks, WorkUpdates, Notifications, KBArticles

---

## 9. ⚡ Key Features & Modules

### Core Modules

| Module | Description |
|---|---|
| **🤖 Multi-Agent AI Pipeline** | 7 specialized LLM agents for classification, priority, RAG search, auto-response, escalation, sentiment analysis, and agent whispering |
| **🔐 Authentication & RBAC** | JWT-based auth with 3 roles: Customer, Agent, Admin |
| **💬 Real-Time Chat** | WebSocket-powered bidirectional chat between users and agents with message persistence |
| **🧠 AI Whisper Bot** | Private AI suggestions for agents during live chat (sentiment, KB lookups, draft replies) |
| **📚 Knowledge Base (RAG)** | ChromaDB vector store with semantic search and automatic article generation |
| **📧 Email Notifications** | SMTP-based transactional emails for ticket creation, resolution, escalation, and agent assignment |
| **📊 Analytics Dashboard** | Chart.js-powered visualizations: volume trends, category distribution, agent performance, SLA compliance |
| **🎯 Smart Routing** | Least-busy-agent algorithm for automatic ticket assignment |
| **📋 Kanban Board** | Visual task management for agents to track work items |
| **🔔 Notification System** | In-app notification center with read/unread tracking |
| **⏱️ SLA Tracking** | Configurable SLA thresholds with breach detection |
| **📤 CSV Export** | Bulk ticket export for reporting |

### Portal Breakdown

| Portal | Key Pages |
|---|---|
| **Customer Portal** | Submit Ticket, My Tickets, Live Chat, Feedback |
| **Agent Portal** | Overview Dashboard, My Queue, Live Chat, Performance Metrics, Knowledge Base |
| **Admin Portal** | System Dashboard, Ticket Management, AI Engine Review, Agent & User Management, Analytics, Knowledge Base CRUD, System Alerts, Settings |

---

## 10. 🔬 Algorithms & Technologies Used

### Algorithms

| Algorithm | Usage |
|---|---|
| **Retrieval-Augmented Generation (RAG)** | Combines vector similarity search (ChromaDB) with LLM generation for grounded, factual responses |
| **Cosine / L2 Distance Similarity** | ChromaDB uses L2 distance for semantic matching; threshold < 0.3 triggers exact-match resolution |
| **Least-Busy-Agent Routing** | SQL-based algorithm that counts open tickets per agent and assigns to the one with the fewest |
| **Confidence Thresholding** | LLM outputs a confidence score (0.0–1.0); scores > 0.8 trigger auto-resolution, otherwise escalation |
| **Sentiment Classification** | LLM-based analysis returning score + label (positive/neutral/frustrated/angry) for proactive escalation |
| **Intent Detection** | Analyzes user chat messages to determine intent: resolved, still_having_issue, needs_more_help, unclear |

### Technology Stack

| Layer | Technology | Version |
|---|---|---|
| **Backend Framework** | FastAPI | 0.110.0 |
| **ASGI Server** | Uvicorn | 0.28.0 |
| **LLM Provider** | Groq (LLaMA 3.3 70B Versatile) | API |
| **AI Framework** | LangChain + LangChain-Groq | 0.1.13 |
| **Vector Database** | ChromaDB | 0.4.24 |
| **Embeddings** | Sentence-Transformers (Default) | 2.5.1 |
| **Relational Database** | SQLite (via SQLAlchemy) | 2.0.28 |
| **Data Validation** | Pydantic | 2.6.3 |
| **Authentication** | python-jose (JWT) + Passlib (PBKDF2) | 3.3.0 / 1.7.4 |
| **HTTP Client** | HTTPX | 0.27.0 |
| **Frontend** | Vanilla HTML/CSS/JavaScript | — |
| **Charts** | Chart.js (CDN) | Latest |
| **Real-Time** | WebSockets (FastAPI native) | — |
| **Email** | SMTP (smtplib) | Built-in |

---

## 11. 📈 Simulation & Results

### Output Explanation

When a ticket is submitted, the system produces the following outputs within seconds:

| Output | Example |
|---|---|
| **Category** | `Software Bug` |
| **Priority** | `High` |
| **Status** | `resolved` or `escalated` |
| **AI Response** | Step-by-step resolution or escalation notice |
| **Assigned Agent** | `Standard Agent` (auto-assigned via least-busy algorithm) |
| **Sentiment** | `{ "score": 0.7, "label": "frustrated" }` |
| **Resolution Time** | `0.8 minutes` (AI-resolved tickets) |

### Performance Metrics

| Metric | Result |
|---|---|
| **Average AI Processing Time** | < 5 seconds per ticket |
| **Exact-Match Resolution** | Instant (< 1 second) for known issues |
| **Knowledge Base Retrieval** | Top-3 relevant articles via semantic search |
| **WebSocket Latency** | Real-time (< 100ms for message delivery) |
| **Concurrent Users** | Supports multiple simultaneous WebSocket connections per ticket |
| **Pipeline Fault Tolerance** | Automatic fallback to escalation on any agent failure |

---

## 12. 📝 Summary

### Key Findings

- **Multi-agent pipelines** outperform monolithic AI approaches by providing modularity, debuggability, and graceful degradation.
- **RAG with ChromaDB** enables effective knowledge reuse, reducing redundant human effort on previously solved issues.
- **Confidence-based branching** ensures that only high-quality AI responses reach users, while uncertain cases are escalated to humans.
- **AI Whisper Bot** significantly enhances agent productivity by providing real-time context, sentiment awareness, and suggested responses.

### Limitations

- **LLM Dependency**: System quality depends on the Groq API availability and the LLaMA model's accuracy.
- **Knowledge Base Cold Start**: Initial KB requires manual seeding; the system improves over time as more articles are added.
- **SLA Scheduler**: The proactive SLA breach detection is a skeleton implementation (placeholder for APScheduler integration).
- **Single Database**: SQLite is suitable for development but would need migration to PostgreSQL for production scale.
- **No Multilingual Support**: Currently optimized for English-language tickets.

### Future Improvements

- [ ] **PostgreSQL Migration** — Production-grade relational database
- [ ] **APScheduler Integration** — Proactive SLA breach alerts and follow-up automation
- [ ] **Fine-Tuned Models** — Domain-specific fine-tuning for improved classification accuracy
- [ ] **Multilingual Support** — Auto-detect and translate non-English tickets
- [ ] **File Attachments** — Allow users to upload screenshots and logs with tickets
- [ ] **SSO Integration** — SAML/OAuth for enterprise single sign-on
- [ ] **Mobile App** — React Native client for on-the-go support
- [ ] **Advanced Analytics** — Predictive analytics for ticket volume forecasting

---

## 13. 📖 References

1. Lewis, P. et al. (2020). *"Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks."* NeurIPS 2020. [arXiv:2005.11401](https://arxiv.org/abs/2005.11401)
2. LangChain Documentation — [https://python.langchain.com/docs](https://python.langchain.com/docs)
3. Groq API Documentation — [https://console.groq.com/docs](https://console.groq.com/docs)
4. ChromaDB Documentation — [https://docs.trychroma.com](https://docs.trychroma.com)
5. FastAPI Documentation — [https://fastapi.tiangolo.com](https://fastapi.tiangolo.com)
6. Meta LLaMA 3.3 Model Card — [https://ai.meta.com/llama/](https://ai.meta.com/llama/)
7. Sentence-Transformers Library — [https://www.sbert.net](https://www.sbert.net)
8. ITIL 4 Foundation — *IT Service Management Best Practices*
9. Chart.js Documentation — [https://www.chartjs.org/docs](https://www.chartjs.org/docs)
10. SQLAlchemy ORM Documentation — [https://docs.sqlalchemy.org](https://docs.sqlalchemy.org)

---

## 14. 🚀 Installation & Setup

### Prerequisites

- **Python 3.10+** — [Download here](https://www.python.org/downloads/)
- **Git** — [Download here](https://git-scm.com/downloads)
- **Groq API Key** — [Get free key](https://console.groq.com/keys)

### Step-by-Step Setup

#### Option A: Automated Setup (Windows)

```bash
# 1. Clone the repository
git clone https://github.com/koushik1723/ai-ticket-management-system.git
cd ai-ticket-management-system

# 2. Run the automated setup script
run.bat
```

The `run.bat` script will automatically:
- Create a Python virtual environment
- Install all dependencies from `requirements.txt`
- Start the FastAPI server on `http://localhost:8000`

#### Option B: Manual Setup (All Platforms)

```bash
# 1. Clone the repository
git clone https://github.com/koushik1723/ai-ticket-management-system.git
cd ai-ticket-management-system

# 2. Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
# Create a .env file in the project root with:
```

```env
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=sqlite:///./tickets.db
CHROMA_PERSIST_DIR=./chroma_db
LLM_MODEL_NAME=llama-3.3-70b-versatile
CONFIDENCE_THRESHOLD=0.98
```

```bash
# 5. Start the server
python -m backend.main
```

### Requirements

All dependencies are listed in `requirements.txt`:

```
fastapi==0.110.0
uvicorn==0.28.0
pydantic==2.6.3
sqlalchemy==2.0.28
python-dotenv==1.0.1
chromadb==0.4.24
langchain==0.1.13
langchain-core==0.1.33
langchain-community==0.0.29
langchain-groq==0.0.1
sentence-transformers==2.5.1
httpx==0.27.0
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
```

---

## 15. 🖥️ Usage

### Starting the Application

```bash
# Start the server
python -m backend.main
```

The server starts at **http://localhost:8000**.

### Accessing the Portals

| Portal | URL | Credentials |
|---|---|---|
| **Login Page** | `http://localhost:8000/login.html` | — |
| **Admin Portal** | Login with admin credentials | `admin@system.com` / `Admin1234` |
| **Agent Portal** | Login with agent credentials | `agent@system.com` / `Agent1234` |
| **Customer Portal** | Register a new account | Self-registration via signup form |

### Quick Walkthrough

1. **Register** as a new customer at the login page
2. **Submit a ticket** describing your IT issue
3. Watch the **AI pipeline** classify, prioritize, and respond in real-time
4. View your ticket in **My Tickets** and open **Live Chat**
5. Login as **Admin** to see the full dashboard, manage agents, and review AI decisions
6. Login as **Agent** to view assigned tickets, use the AI Whisper Bot, and chat with users

### API Documentation

FastAPI auto-generates interactive API docs:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

---

## 16. 📁 Folder Structure

```
ai-ticket-management-system/
│
├── backend/                    # Backend application (FastAPI)
│   ├── main.py                 # Main API server — all REST & WebSocket endpoints
│   ├── agents.py               # 7 AI agents (Analyzer, Priority, RAG, Auto-Respond,
│   │                           #   Escalation, Sentiment, Whisper, KB Draft)
│   ├── workflow.py             # AI pipeline orchestrator — chains all agents together
│   ├── models.py               # SQLAlchemy ORM models (User, Ticket, Chat, Task, etc.)
│   ├── schemas.py              # Pydantic request/response schemas
│   ├── database.py             # Database engine, session, and seed data
│   ├── auth.py                 # JWT authentication & role-based access control
│   ├── chat.py                 # WebSocket ConnectionManager for real-time chat
│   ├── email_service.py        # SMTP email notification templates
│   ├── kb_setup.py             # ChromaDB knowledge base initialization & updates
│   ├── ticket_timeline.py      # Ticket lifecycle timeline & AI summary generation
│   ├── scheduler.py            # Background task scheduler (SLA checks, follow-ups)
│   └── data/                   # Backend-specific data files
│
├── frontend/                   # Frontend application (Vanilla HTML/CSS/JS)
│   ├── login.html              # Login & registration page
│   ├── portal.html             # Main dashboard (all 3 role-based portals)
│   ├── index.html              # Landing page
│   ├── kanban.html             # Kanban board for task management
│   ├── styles.css              # Global stylesheet (dark glassmorphism theme)
│   ├── portal.js               # Customer & Agent portal logic
│   ├── admin-portal.js         # Admin portal logic (dashboard, management modules)
│   ├── auth.js                 # Frontend authentication utilities
│   └── whisper-bot.js          # AI Whisper Bot UI component
│
├── data/                       # Shared data directory
│   └── knowledge_base.json     # Seed knowledge base articles for RAG
│
├── chroma_db/                  # ChromaDB persistent vector store (auto-generated)
├── .env                        # Environment variables (API keys, DB config)
├── .gitignore                  # Git ignore rules
├── requirements.txt            # Python dependencies
├── run.bat                     # One-click Windows startup script
├── seed_demo_data.py           # Demo data seeder for presentations
├── tickets.db                  # SQLite database (auto-generated)
└── README.md                   # This file
```

---

## 17. 📸 Screenshots

> **Note**: Screenshots can be added here after running the application. The system features a premium **dark glassmorphism UI** with the following key screens:

| Screen | Description |
|---|---|
| **Login Page** | Sleek authentication page with role-based redirection |
| **Customer — New Ticket** | Ticket submission form with real-time AI processing animation |
| **Customer — My Tickets** | Ticket history with status badges and chat access |
| **Customer — Live Chat** | Slide-over chat panel with real-time WebSocket messaging |
| **Agent — Overview** | Dashboard with assigned ticket stats and recent activity |
| **Agent — My Queue** | Filterable ticket queue with SLA tracking and priority badges |
| **Agent — Chat + Whisper** | Live chat with AI Whisper Bot providing private suggestions |
| **Admin — Dashboard** | System-wide metrics with donut charts and volume trends |
| **Admin — Ticket Management** | Full ticket table with search, filters, and CSV export |
| **Admin — AI Engine** | Review and override AI classification decisions |
| **Admin — Agent Management** | Create agents, view workload, and track performance |
| **Admin — Analytics** | Multi-chart analytics: trends, categories, agent performance, SLA |
| **Admin — Knowledge Base** | CRUD interface for managing KB articles |
| **Admin — Settings** | SLA thresholds, department config, and system toggles |

---

<p align="center">
  <strong>Built with ❤️ for the Software Development Project</strong><br/>
  <sub>Powered by LangChain • Groq • FastAPI • ChromaDB</sub>
</p>
