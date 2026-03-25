# AI Ticket Management System 🎫🤖

An intelligent, AI-powered support ticketing platform designed to automate and enhance support operations using advanced LLMs and real-time communication.

## 🚀 Features

- **🧠 AI-Driven Ticket Analysis**:
  - Automated priority assessment and category assignment.
  - Real-time sentiment analysis of user inquiries.
  - Knowledge Base (KB) integration for automated solution finding.

- **💬 Real-Time AI Support (AI Whisperer)**:
  - WebSocket-enabled chat for instant support.
  - AI-generated status updates and greetings.
  - Intelligent "Whisper" notifications for agents to assist with user replies.

- **📊 Unified Dashboard**:
  - Role-based views for **Users**, **Agents**, and **Admins**.
  - Advanced analytics for admins: Ticket volume trends, sentiment reporting, and agent performance metrics.
  - Interactive Kanban board for ticket lifecycle management.

- **📧 Automated Notifications**:
  - Email alerts for ticket creation, assignment, escalation, and resolution.

## 🛠️ Tech Stack

- **Backend**: [FastAPI](https://fastapi.tiangolo.com/) (Python)
- **AI Orchestration**: [LangChain](https://www.langchain.com/) & [Groq](https://groq.com/)
- **Database**: 
  - [SQLAlchemy](https://www.sqlalchemy.org/) with SQLite for relational data.
  - [ChromaDB](https://www.trychroma.com/) for vector-based Knowledge Base.
- **Frontend**: Vanilla [JavaScript](https://developer.mozilla.org/en-US/docs/Web/JavaScript), [HTML5](https://developer.mozilla.org/en-US/docs/Web/HTML), and [CSS3](https://developer.mozilla.org/en-US/docs/Web/CSS).
- **Other**: [WebSocket](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API) for real-time messaging, [Pydantic](https://docs.pydantic.dev/) for data validation.

## ⚙️ Installation & Setup

1. **Clone the repository**:
   ```powershell
   git clone <repository-url>
   cd sdp_project
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Environment Setup**:
   Create a `.env` file in the root directory:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   DATABASE_URL=sqlite:///./tickets.db
   ```

4. **Launch the Server**:
   ```powershell
   uvicorn backend.main:app --reload
   ```

5. **Access the Application**:
   Open `frontend/login.html` in your browser.

## 📂 Project Structure

- `backend/`: Core logic, API routes, AI agents, and database models.
- `frontend/`: UI components, styles, and client-side logic.
- `chroma_db/`: Vector store data for AI knowledge grounding.
- `data/`: Sample data and exported metrics.
- `tickets.db`: Local SQLite database.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📄 License

This project is licensed under the MIT License.
