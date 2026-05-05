import uuid
import os
import io
import csv
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException, status, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from typing import List, Optional, Any
from datetime import datetime, timedelta
from pydantic import BaseModel

from backend.database import init_db, get_db, seed_admin
from backend.models import Ticket, StatusEnum, User, ChatMessage, Task, WorkUpdate, Notification, KBArticle, SystemSettings
from backend.schemas import TicketCreate, TicketResponse, StatsResponse, UserCreate, UserLogin, UserResponse, TaskCreate, TaskUpdate, TaskResponse, WorkUpdateCreate, WorkUpdateResponse
from backend.workflow import process_ticket, get_ticket_stats
from backend.kb_setup import setup_knowledge_base, add_to_knowledge_base
from backend.auth import create_access_token, decode_token, get_current_active_user, get_password_hash, ACCESS_TOKEN_EXPIRE_MINUTES, require_role, oauth2_scheme, get_current_admin
from backend.chat import manager
from backend.agents import (analyze_ticket, assess_priority, check_exact_match,
    find_solution, generate_auto_response, escalate_ticket,
    ai_chat_response, analyze_sentiment,
    generate_greeting_message, analyze_user_reply_intent,
    detect_update_request, generate_agent_ping_message, generate_waiting_message,
    generate_agent_whisper, generate_kb_draft)
from backend.email_service import send_ticket_created_email, send_ticket_resolved_email, send_ticket_escalated_email, send_agent_assigned_email
from backend.ticket_timeline import get_ticket_timeline, generate_ai_summary

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = next(get_db())
    seed_admin(db)
    setup_knowledge_base()
    yield

app = FastAPI(title="AI Ticket Management System", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/auth/register")
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Public registration is now exclusively for customers
    hashed_password = get_password_hash(user.password)

    db_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hashed_password,
        role="user", # Enforce user role for public signups
        employee_id=None # No employee ID for customers
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": db_user.id, "role": db_user.role}, expires_delta=access_token_expires
    )
    return {
        "access_token": access_token, 
        "role": db_user.role,
        "name": db_user.name,
        "user_id": str(db_user.id),
        "token_type": "bearer"
    }

@app.post("/api/auth/login")
def login_user(user_login: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_login.email).first()
    from backend.auth import verify_password
    if not user or not verify_password(user_login.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
        
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.id, "role": user.role}, expires_delta=access_token_expires
    )
    return {
        "access_token": access_token, 
        "role": user.role,
        "name": user.name,
        "user_id": str(user.id),
        "employee_id": user.employee_id,
        "token_type": "bearer"
    }

@app.get("/api/auth/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_active_user)):
    return current_user

# --- EXISING ENDPOINTS UNTOUCHED ---

@app.post("/api/tickets", response_model=TicketResponse)
async def create_ticket(
    ticket_data: TicketCreate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_active_user)
):
    new_ticket_id = str(uuid.uuid4())
    
    new_ticket = Ticket(
        id=new_ticket_id,
        title=ticket_data.title,
        description=ticket_data.description,
        submitter_name=ticket_data.submitter_name,
        submitter_email=ticket_data.submitter_email.lower().strip(),
        user_id=current_user.id if current_user else None,
        status=StatusEnum.PENDING
    )
    
    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)
    
    background_tasks.add_task(process_ticket, new_ticket_id)

    # Send creation confirmation email
    send_ticket_created_email(
        to_email=ticket_data.submitter_email,
        ticket_title=ticket_data.title,
        ticket_id=new_ticket_id,
        submitter_name=ticket_data.submitter_name
    )

    # Create notification for the user
    if current_user:
        notif = Notification(
            user_id=current_user.id,
            message=f"Your ticket '{ticket_data.title}' has been submitted and is being analyzed by AI.",
            type="info",
            ticket_id=new_ticket_id
        )
        db.add(notif)
        db.commit()

    return new_ticket

@app.get("/api/tickets", response_model=List[TicketResponse])
def get_all_tickets(
    db: Session = Depends(get_db),
    search: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
    agent_id: Optional[str] = None,
):
    query = db.query(Ticket)
    if search:
        query = query.filter(
            (Ticket.title.ilike(f"%{search}%")) |
            (Ticket.submitter_name.ilike(f"%{search}%")) |
            (Ticket.submitter_email.ilike(f"%{search}%")) |
            (Ticket.description.ilike(f"%{search}%"))
        )
    if status:
        query = query.filter(Ticket.status == status)
    if priority:
        query = query.filter(Ticket.priority == priority)
    if department:
        query = query.filter(Ticket.department == department)
    if category:
        query = query.filter(Ticket.category == category)
    if agent_id:
        if agent_id == "unassigned":
            query = query.filter(Ticket.assigned_to_id == None)
        else:
            query = query.filter(Ticket.assigned_to_id == agent_id)
    tickets = query.order_by(Ticket.created_at.desc()).all()
    return tickets

@app.get("/api/tickets/mine", response_model=List[TicketResponse])
def get_my_tickets(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    tickets = (
        db.query(Ticket)
        .filter((Ticket.user_id == current_user.id) | (Ticket.submitter_email == current_user.email.lower().strip()))
        .order_by(Ticket.created_at.desc())
        .all()
    )
    return tickets

@app.get("/api/my-assigned-tickets", response_model=List[TicketResponse])
def get_my_assigned_tickets(current_user: User = Depends(require_role("agent", "admin")), db: Session = Depends(get_db)):
    tickets = (
        db.query(Ticket)
        .filter(Ticket.assigned_to_id == current_user.id)
        .order_by(Ticket.created_at.desc())
        .all()
    )
    return tickets

@app.get("/api/agent/dashboard-stats")
def get_agent_dashboard_stats(current_user: User = Depends(require_role("agent")), db: Session = Depends(get_db)):
    from sqlalchemy import func
    from datetime import datetime
    today = datetime.utcnow().date()
    
    assigned = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id).count()
    open_tickets = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING])).count()
    in_progress = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status == StatusEnum.PROCESSING).count()
    pending_user = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status == "waiting_for_user").count()
    resolved = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status == StatusEnum.RESOLVED).count()
    high_priority = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.priority.in_(["high", "critical"]), Ticket.status != StatusEnum.RESOLVED).count()
    escalated = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status == StatusEnum.ESCALATED).count()
    todays_closed = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status == StatusEnum.RESOLVED, func.date(Ticket.resolved_at) == today).count()
    
    return {
        "assigned": assigned,
        "open": open_tickets,
        "in_progress": in_progress,
        "pending_user": pending_user,
        "resolved": resolved,
        "high_priority": high_priority,
        "escalated": escalated,
        "todays_closed": todays_closed
    }

@app.get("/api/agent/tickets", response_model=List[TicketResponse])
def get_agent_tickets(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent")),
    search: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    department: Optional[str] = None,
    category: Optional[str] = None,
):
    query = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id)
    if search:
        query = query.filter(
            (Ticket.title.ilike(f"%{search}%")) |
            (Ticket.submitter_name.ilike(f"%{search}%")) |
            (Ticket.submitter_email.ilike(f"%{search}%"))
        )
    if status:
        query = query.filter(Ticket.status == status)
    if priority:
        query = query.filter(Ticket.priority == priority)
    if department:
        query = query.filter(Ticket.department == department)
    if category:
        query = query.filter(Ticket.category == category)
    tickets = query.order_by(Ticket.created_at.desc()).all()
    return tickets

@app.get("/api/agent/performance")
def get_agent_performance_metrics(current_user: User = Depends(require_role("agent")), db: Session = Depends(get_db)):
    from sqlalchemy import func, Float
    resolved_count = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status == StatusEnum.RESOLVED).count()
    pending_count = db.query(Ticket).filter(Ticket.assigned_to_id == current_user.id, Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING])).count()
    avg_minutes = db.query(func.avg(func.cast(Ticket.resolution_minutes, Float))).filter(
        Ticket.assigned_to_id == current_user.id,
        Ticket.resolution_minutes != None
    ).scalar() or 0
    cssat = 4.8 # Mock CSSAT
    return {
        "total_resolved": resolved_count,
        "pending": pending_count,
        "avg_resolution_time": round(avg_minutes, 1),
        "cssat": cssat
    }

@app.get("/api/analytics/overview")
def get_analytics_overview(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    total = db.query(Ticket).count()
    resolved = db.query(Ticket).filter(Ticket.status == StatusEnum.RESOLVED).count()
    pending = db.query(Ticket).filter(Ticket.status == StatusEnum.PENDING).count()
    escalated = db.query(Ticket).filter(Ticket.status == StatusEnum.ESCALATED).count()
    return {
        "total": total,
        "resolved": resolved,
        "pending": pending,
        "escalated": escalated
    }

@app.get("/api/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


class StatusUpdate(BaseModel):
    status: str
    comment: Optional[str] = None

@app.post("/api/tickets/{ticket_id}/work-updates", response_model=WorkUpdateResponse)
def create_work_update(
    ticket_id: str,
    payload: WorkUpdateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent", "admin"))
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
        
    update = WorkUpdate(
        ticket_id=ticket_id,
        agent_id=current_user.id,
        agent_name=current_user.name,
        update_type=payload.update_type,
        content=payload.content,
        is_visible_to_user=payload.is_visible_to_user
    )
    db.add(update)
    db.commit()
    db.refresh(update)
    return update

@app.get("/api/tickets/{ticket_id}/work-updates", response_model=List[WorkUpdateResponse])
def get_work_updates(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent", "admin"))
):
    updates = db.query(WorkUpdate).filter(WorkUpdate.ticket_id == ticket_id).order_by(WorkUpdate.created_at.asc()).all()
    return updates

@app.patch("/api/tickets/{ticket_id}/status", response_model=TicketResponse)
async def update_ticket_status(
    ticket_id: str,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role('agent', 'admin')),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    allowed = {"pending", "processing", "escalated", "resolved", "waiting_for_user"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid status value")

    old_status = ticket.status
    ticket.status = payload.status
    ticket.updated_at = datetime.utcnow()

    if payload.comment:
        update = WorkUpdate(
            ticket_id=ticket_id,
            agent_id=current_user.id,
            agent_name=current_user.name,
            update_type="status_change",
            content=f"Status changed from {old_status} to {payload.status}. Comment: {payload.comment}",
            is_visible_to_user=False
        )
        db.add(update)
    
    if payload.status == "resolved" and old_status != "resolved":
        ticket.resolved_at = datetime.utcnow()
        if ticket.created_at:
            time_diff = (ticket.resolved_at - ticket.created_at).total_seconds() / 60.0
            ticket.resolution_minutes = round(time_diff, 1)
        
        # Add a final message to the chat
        resolved_text = f"This ticket has been marked as RESOLVED by {current_user.name}."
        res_msg = ChatMessage(
            id=str(uuid.uuid4()),
            ticket_id=ticket_id,
            user_id=current_user.id,
            message=resolved_text,
            is_bot=False,
            created_at=datetime.utcnow()
        )
        db.add(res_msg)

        # Send resolution email
        try:
            send_ticket_resolved_email(
                to_email=ticket.submitter_email,
                ticket_title=ticket.title,
                ticket_id=ticket.id,
                submitter_name=ticket.submitter_name,
                ai_response=ticket.resolution_summary or ticket.ai_response or f"Your ticket has been manually resolved by agent {current_user.name}."
            )
        except Exception as e:
            print(f"Error sending resolution email: {e}")

        # Broadcast update to websocket
        await manager.broadcast_to_ticket(ticket_id, {
            "type": "ticket_resolved",
            "sender_name": "System",
            "sender_role": "system",
            "content": resolved_text,
            "is_ai": False,
            "timestamp": datetime.utcnow().isoformat(),
            "ticket_resolved": True
        })

    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


class FeedbackRequest(BaseModel):
    ticket_id: Optional[str] = None
    feedback: str
    rating: Optional[int] = None


@app.post("/api/ai/feedback")
async def receive_whisper_feedback(request: FeedbackRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Store feedback received via Whisper Bot"""
    # Create a work update record for feedback
    update = WorkUpdate(
        ticket_id=request.ticket_id if request.ticket_id else "general",
        agent_id=current_user.id,
        agent_name=current_user.name,
        update_type="feedback",
        content=f"User Feedback: {request.feedback} (Rating: {request.rating}/5 if provided)",
        is_visible_to_user=False
    )
    db.add(update)
    db.commit()
    return {"status": "success", "message": "Thank you for your feedback!"}


class AssignRequest(BaseModel):
    agent_id: str


class AssignTicketRequest(BaseModel):
    agent_id: str

@app.post("/api/tickets/{ticket_id}/assign")
async def assign_ticket(ticket_id: str, request: AssignTicketRequest, db=Depends(get_db), current_user=Depends(get_current_active_user)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if current_user.role == "agent":
        if ticket.assigned_to_id and ticket.assigned_to_id != current_user.id:
            raise HTTPException(status_code=403, detail="Ticket already assigned to another agent")
        ticket.assigned_to_id = current_user.id
        ticket.assigned_agent_name = current_user.name
    elif current_user.role == "admin":
        agent_id = request.agent_id
        # If admin clicks "Assign to Me", use their own ID
        if not agent_id:
            agent_id = current_user.id
        agent = db.query(User).filter(User.id == agent_id).first()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        ticket.assigned_to_id = agent.id
        ticket.assigned_agent_name = agent.name
    else:
        raise HTTPException(status_code=403, detail="Not authorized")
    db.commit()
    db.refresh(ticket)
    
    try:
        await manager.broadcast_to_ticket(ticket_id, {
            "type": "ticket_assigned",
            "agent_name": ticket.assigned_agent_name,
            "message": f"Ticket assigned to {ticket.assigned_agent_name}"
        })
    except Exception as e:
        print(f"Broadcast error (non-fatal): {e}")

    # Send email to assigned agent
    try:
        assigned_agent = db.query(User).filter(User.id == ticket.assigned_to_id).first()
        if assigned_agent:
            send_agent_assigned_email(
                agent_email=assigned_agent.email,
                agent_name=assigned_agent.name,
                ticket_title=ticket.title,
                ticket_id=str(ticket.id),
                submitter_name=ticket.submitter_name
            )
            # Create notification for agent
            notif = Notification(
                user_id=assigned_agent.id,
                message=f"New ticket assigned: '{ticket.title}'",
                type="assignment",
                ticket_id=ticket_id
            )
            db.add(notif)
            db.commit()
    except Exception as e:
        print(f"Post-assign notification error (non-fatal): {e}")

    return ticket


@app.post("/api/tickets/{ticket_id}/take")
async def take_ticket(ticket_id: str, db=Depends(get_db), current_user=Depends(require_role("agent"))):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if ticket.assigned_to_id:
        raise HTTPException(status_code=400, detail="Ticket already assigned")
    ticket.assigned_to_id = current_user.id
    ticket.assigned_agent_name = current_user.name
    db.commit()
    db.refresh(ticket)
    return ticket

@app.get("/api/tickets/unassigned")
async def get_unassigned_tickets(db=Depends(get_db), current_user=Depends(require_role("agent", "admin"))):
    tickets = db.query(Ticket).filter(
        Ticket.assigned_to_id == None,
        Ticket.status != "resolved"
    ).order_by(Ticket.created_at.desc()).all()
    return tickets


@app.get("/api/stats", response_model=StatsResponse)
def get_stats():
    stats = get_ticket_stats()
    return stats


@app.get("/api/agents")
def get_agents_list(db: Session = Depends(get_db), current_user=Depends(require_role("admin", "agent"))):
    """Returns all agents with their current open ticket count for assignment dropdowns."""
    from sqlalchemy import func
    agents = db.query(User).filter(User.role == "agent").all()
    result = []
    for agent in agents:
        open_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == agent.id,
            Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING, StatusEnum.ESCALATED])
        ).scalar() or 0
        result.append({
            "id": agent.id,
            "name": agent.name,
            "email": agent.email,
            "department": agent.department or "General",
            "open_tickets": open_count
        })
    return sorted(result, key=lambda x: x["open_tickets"])


@app.websocket("/ws/chat/{ticket_id}")
async def websocket_chat(ticket_id: str, websocket: WebSocket, token: str):
    db_gen = get_db()
    db = next(db_gen)
    try:
        try:
            payload = decode_token(token)
            if isinstance(payload, dict):
                user_id = payload.get("sub")
            else:
                user_id = payload.sub
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                await websocket.close(code=1008)
                return
        except Exception:
            await websocket.close(code=1008)
            return

        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            await websocket.close(code=1008)
            return

        await manager.connect(websocket, ticket_id)

        # Send recent history (only real user/agent messages, not old AI bot messages)
        recent_msgs = (
            db.query(ChatMessage)
            .filter(ChatMessage.ticket_id == ticket_id, ChatMessage.is_bot == False)
            .order_by(ChatMessage.created_at.asc())
            .limit(20)
            .all()
        )

        for msg in recent_msgs:
            # Look up actual sender name from User table
            sender_name = "System"
            sender_role = "system"
            if msg.user_id:
                sender = db.query(User).filter(User.id == msg.user_id).first()
                if sender:
                    sender_name = sender.name
                    sender_role = sender.role
            msg_payload = {
                "id": msg.id,
                "sender_name": sender_name,
                "sender_role": sender_role,
                "content": msg.message,
                "is_ai": False,
                "timestamp": msg.created_at.isoformat() if msg.created_at else None,
            }
            await manager.send_personal(websocket, msg_payload)

        try:
            while True:
                data = await websocket.receive_text()
                try:
                    payload = json.loads(data)
                except Exception:
                    continue

                content = payload.get("content", "").strip()
                if not content:
                    continue

                # Save the message
                chat_msg = ChatMessage(
                    ticket_id=ticket_id,
                    user_id=user.id,
                    message=content,
                    is_bot=False,
                    created_at=datetime.utcnow(),
                )
                db.add(chat_msg)
                db.commit()
                db.refresh(chat_msg)

                # Broadcast to everyone in this ticket's chat room (user + agent)
                msg_payload = {
                    "id": chat_msg.id,
                    "sender_name": user.name,
                    "sender_role": user.role,
                    "content": content,
                    "is_ai": False,
                    "timestamp": chat_msg.created_at.isoformat() if chat_msg.created_at else None,
                }
                await manager.broadcast_to_ticket(ticket_id, msg_payload)

                # If a user sends a message, generate a private AI Whisper hint for the assigned agent
                if user.role == "user":
                    try:
                        ticket_ctx = {"title": ticket.title, "category": ticket.category, "priority": ticket.priority}
                        whisper = generate_agent_whisper(ticket_ctx, content)
                        await manager.broadcast_to_ticket(ticket_id, {
                            "type": "whisper",
                            "whisper": whisper,
                            "timestamp": datetime.utcnow().isoformat()
                        })
                    except Exception as e:
                        print(f"Whisper generation error (non-fatal): {e}")

                    # Sentiment tracking
                    try:
                        sentiment = analyze_sentiment(content)
                        ticket.sentiment_score = sentiment.get("score")
                        ticket.sentiment_label = sentiment.get("label")
                        db.commit()

                    except Exception:
                        pass

                # If the agent marks resolved via chat
                if user.role in ("agent", "admin") and content.lower().strip() in ("resolved", "issue resolved", "problem resolved", "ticket resolved", "marked resolved"):
                    ticket.status = "resolved"
                    ticket.resolved_at = datetime.utcnow()
                    if ticket.created_at:
                        ticket.resolution_minutes = round((ticket.resolved_at - ticket.created_at).total_seconds() / 60.0, 1)
                    db.commit()
                    
                    resolved_notice = f"✅ This ticket has been marked as resolved by {user.name}."
                    res_msg = ChatMessage(id=str(uuid.uuid4()), ticket_id=ticket_id, user_id=None, message=resolved_notice, is_bot=True, created_at=datetime.utcnow())
                    db.add(res_msg)
                    db.commit()
                    await manager.broadcast_to_ticket(ticket_id, {
                        "sender_name": "System",
                        "sender_role": "system",
                        "content": resolved_notice,
                        "is_ai": True,
                        "timestamp": datetime.utcnow().isoformat(),
                        "ticket_resolved": True
                    })

        except WebSocketDisconnect:
            manager.disconnect(websocket, ticket_id)
    finally:
        db.close()


@app.get("/api/tickets/{ticket_id}/messages")
def get_ticket_messages(ticket_id: str, db: Session = Depends(get_db)):
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.ticket_id == ticket_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )

    result = []
    for msg in messages:
        sender_name = "AI Agent" if msg.is_bot else None
        sender_role = "ai" if msg.is_bot else None
        if not msg.is_bot and msg.user_id:
            user = db.query(User).filter(User.id == msg.user_id).first()
            if user:
                sender_name = user.name
                sender_role = user.role

        result.append({
            "id": msg.id,
            "sender_name": sender_name,
            "sender_role": sender_role,
            "content": msg.message,
            "is_ai": bool(msg.is_bot),
            "timestamp": msg.created_at.isoformat() if msg.created_at else None,
        })

    return result


@app.get("/api/analytics/volume")
def get_volume_analytics():
    """14-day ticket volume trend"""
    db = next(get_db())
    from sqlalchemy import func
    from datetime import timedelta
    
    data = []
    for i in range(14, -1, -1):
        date = datetime.utcnow().date() - timedelta(days=i)
        count = db.query(func.count(Ticket.id)).filter(
            func.date(Ticket.created_at) == date
        ).scalar() or 0
        data.append({"date": date.strftime("%b %d"), "count": count})
    return data


@app.get("/api/analytics/sentiment")
def get_sentiment_analytics():
    """14-day frustrated sentiment trend"""
    db = next(get_db())
    from sqlalchemy import func
    from datetime import timedelta
    
    data = []
    for i in range(14, -1, -1):
        date = datetime.utcnow().date() - timedelta(days=i)
        frustrated = db.query(func.count(Ticket.id)).filter(
            func.date(Ticket.created_at) == date,
            Ticket.sentiment_label == "frustrated"
        ).scalar() or 0
        total = db.query(func.count(Ticket.id)).filter(
            func.date(Ticket.created_at) == date
        ).scalar() or 1
        percent = (frustrated / total * 100) if total > 0 else 0
        data.append({"date": date.strftime("%b %d"), "frustrated_percent": round(percent, 1)})
    return data


@app.get("/api/analytics/categories")
def get_categories_analytics():
    """Category distribution"""
    db = next(get_db())
    from sqlalchemy import func
    
    categories = db.query(
        Ticket.category,
        func.count(Ticket.id).label('count')
    ).group_by(Ticket.category).all()
    
    return [{"category": cat or "General", "count": count} for cat, count in categories]


@app.get("/api/analytics/resolution-time")
def get_resolution_time_analytics(db: Session = Depends(get_db)):
    """Average resolution time by category"""
    from sqlalchemy import func
    
    # resolution_minutes is already Float in models.py
    categories = db.query(
        Ticket.category,
        func.avg(Ticket.resolution_minutes).label('avg_minutes')
    ).filter(Ticket.resolution_minutes != None).group_by(Ticket.category).all()
    
    return [{"category": cat or "General", "avg_hours": round((mins or 0) / 60, 1)} for cat, mins in categories]


@app.get("/api/analytics/agent-performance")
def get_agent_performance():
    """Agent performance metrics"""
    db = next(get_db())
    from sqlalchemy import func, Float
    
    agents = db.query(User).filter(User.role == "agent").all()
    
    result = []
    for agent in agents:
        open_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == agent.id,
            Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING])
        ).scalar() or 0
        resolved_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == agent.id,
            Ticket.status == StatusEnum.RESOLVED
        ).scalar() or 0
        avg_minutes = db.query(func.avg(func.cast(Ticket.resolution_minutes, Float))).filter(
            Ticket.assigned_to_id == agent.id,
            Ticket.resolution_minutes != None
        ).scalar() or 0
        
        result.append({
            "id": agent.id,
            "name": agent.name,
            "department": agent.department or "General",
            "open_count": open_count,
            "resolved_count": resolved_count,
            "avg_resolution_minutes": avg_minutes
        })
    
    return result


@app.post("/api/ai/whisper-chat")
async def ai_whisper_chat(request: Request, db: Session = Depends(get_db)):
    """General AI interaction for the floating Whisper Bot with ticket update awareness"""
    chat_request = await request.json()
    user_id = None
    user_name = "User"
    user_email = ""
    user_role = "user"
    
    # Extract token from headers
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        try:
            payload = decode_token(token)
            user_id = payload.get("sub")
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                user_name = user.name
                user_email = (user.email or "").lower().strip()
                user_role = user.role
            else:
                raise HTTPException(status_code=401, detail="Invalid user session")
        except Exception as e:
            print(f"Whisper Auth Error: {e}")
            raise HTTPException(status_code=401, detail="Authentication failed")
    else:
        raise HTTPException(status_code=401, detail="Authentication required")

    user_message = chat_request.get("message", "")
    if not user_message:
        raise HTTPException(status_code=400, detail="Empty message")
    
    # Context building based on role
    ticket_info = ""
    if user_role == "admin":
        # Global context for Admin
        total = db.query(Ticket).count()
        pending = db.query(Ticket).filter(Ticket.status == StatusEnum.PENDING).count()
        resolved = db.query(Ticket).filter(Ticket.status == StatusEnum.RESOLVED).count()
        ticket_info = f"System Overview: Total {total} tickets ({pending} pending, {resolved} resolved). You are an Admin."
    elif user_role == "agent":
        # Agent context: Assigned tickets
        assigned_tickets = db.query(Ticket).filter(Ticket.assigned_to_id == user_id).all()
        open_count = sum(1 for t in assigned_tickets if t.status in [StatusEnum.PENDING, StatusEnum.PROCESSING])
        ticket_info = f"Agent Context: You have {len(assigned_tickets)} total assigned tickets, with {open_count} currently open."
        if assigned_tickets:
            latest = sorted(assigned_tickets, key=lambda x: x.created_at, reverse=True)[0]
            ticket_info += f" Your latest assignment is '{latest.title}' ({latest.status})."
    else:
        # Standard User context: Only their own tickets
        user_tickets = db.query(Ticket).filter((Ticket.user_id == user_id) | (Ticket.submitter_email == user_email)).all()
        if user_tickets:
            latest = sorted(user_tickets, key=lambda x: x.created_at, reverse=True)[0]
            ticket_info = f"User Context: You have {len(user_tickets)} tickets. Your latest ticket '{latest.title}' is currently {latest.status}."
        else:
            ticket_info = "User Context: You have no active tickets."
    
    from backend.agents import llm
    try:
        prompt = f"""You are the 'AI Whisperer', an advanced support companion for the AI Ticket Management System.
        
User: {user_name} (Role: {user_role})
Context: {ticket_info}
User message: '{user_message}'

Your Goals:
1. Provide a helpful, concise reply (max 2-3 sentences).
2. If the user is an 'admin', acknowledge their administrative status and provide high-level system metrics from the context (e.g., 'Currently, there are X tickets in the system...').
3. If the user is an 'agent', focus on their assigned tickets and workload.
4. If the user is a 'user', only discuss THEIR tickets mentioned in the context.
5. If the user is expressing frustration or giving feedback, acknowledge it warmly and mention they can now submit formal feedback via the 'Give Feedback' button (💬) in this chat header.
6. Always be professional, warm, and encourage the user.

Format your response as plain text."""
        response = llm.invoke(prompt)
        return {"reply": response.content.strip()}
    except Exception as e:
        import traceback
        print(f"Whisper Bot Error: {e}")
        traceback.print_exc()
        return {"reply": "I'm having a little trouble thinking right now. Please try again!"}

@app.get("/api/tickets/{ticket_id}/suggest-agent")
def suggest_agent(ticket_id: str):
    """Suggest agents for ticket assignment based on workload and expertise"""
    db = next(get_db())
    from sqlalchemy import func
    
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    agents = db.query(User).filter(User.role == "agent").all()
    
    suggestions = []
    for agent in agents:
        open_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == agent.id,
            Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING])
        ).scalar() or 0
        
        # Simple scoring: lower workload = higher score (0-1)
        max_workload = 10
        workload_score = max(0, 1 - (open_count / max_workload))
        
        suggestions.append({
            "id": agent.id,
            "name": agent.name,
            "score": workload_score
        })
    
    return sorted(suggestions, key=lambda x: x['score'], reverse=True)


@app.post("/api/admin/create-staff")
def create_staff(formData: UserCreate, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    """Admin creates new staff member (Agent or Admin)"""
    db_user = db.query(User).filter(User.email == formData.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = get_password_hash(formData.password)
    employee_id = formData.employee_id.strip() if formData.employee_id else None
    
    # Allow specifying role, default to agent
    target_role = formData.role if formData.role in ["agent", "admin"] else "agent"

    db_user = User(
        name=formData.name,
        email=formData.email,
        hashed_password=hashed_password,
        role=target_role,
        employee_id=employee_id,
        department=formData.department
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return {"id": db_user.id, "name": db_user.name, "email": db_user.email, "role": db_user.role}


@app.post("/api/tasks")
async def create_task(task: TaskCreate, db=Depends(get_db), current_user=Depends(require_role("admin", "agent"))):
    new_task = Task(
        ticket_id=task.ticket_id,
        title=task.title,
        description=task.description,
        assigned_to=task.assigned_to,
        priority=task.priority,
        work_type=task.work_type,
        created_by=current_user.name,
        status="todo"
    )
    if task.assigned_to:
        agent = db.query(User).filter(User.id == task.assigned_to).first()
        if agent:
            new_task.assigned_agent_name = agent.name
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task

@app.get("/api/tasks/ticket/{ticket_id}")
async def get_tasks(ticket_id: str, db=Depends(get_db), current_user=Depends(get_current_active_user)):
    tasks = db.query(Task).filter(Task.ticket_id == ticket_id).order_by(Task.created_at).all()
    return tasks

@app.patch("/api/tasks/{task_id}")
async def update_task(task_id: str, update: TaskUpdate, db=Depends(get_db), current_user=Depends(require_role("admin", "agent"))):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if update.status:
        task.status = update.status
        if update.status == "done":
            task.completed_at = datetime.utcnow()
    if update.title: task.title = update.title
    if update.description: task.description = update.description
    if update.priority: task.priority = update.priority
    if update.assigned_to:
        task.assigned_to = update.assigned_to
        agent = db.query(User).filter(User.id == update.assigned_to).first()
        if agent: task.assigned_agent_name = agent.name
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    return task

@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str, db=Depends(get_db), current_user=Depends(require_role("admin"))):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return {"message": "Task deleted"}

@app.get("/api/my-tasks")
async def get_my_tasks(db=Depends(get_db), current_user=Depends(require_role("agent", "admin"))):
    tasks = db.query(Task).filter(Task.assigned_to == current_user.id).order_by(Task.created_at.desc()).all()
    return tasks


@app.post("/api/work-updates")
async def create_work_update(update: WorkUpdateCreate, db=Depends(get_db), current_user=Depends(require_role("agent", "admin"))):
    new_update = WorkUpdate(
        ticket_id=update.ticket_id,
        agent_id=current_user.id,
        agent_name=current_user.name,
        update_type=update.update_type,
        content=update.content,
        is_visible_to_user=update.is_visible_to_user
    )
    db.add(new_update)
    db.commit()
    db.refresh(new_update)
    ticket = db.query(Ticket).filter(Ticket.id == update.ticket_id).first()
    if ticket:
        await manager.broadcast_to_ticket(update.ticket_id, {
            "type": "work_update",
            "agent_name": current_user.name,
            "update_type": update.update_type,
            "content": update.content,
            "is_visible_to_user": update.is_visible_to_user,
            "timestamp": datetime.utcnow().isoformat()
        })
    return new_update

@app.get("/api/work-updates/{ticket_id}")
async def get_work_updates(ticket_id: str, db=Depends(get_db), current_user=Depends(get_current_active_user)):
    query = db.query(WorkUpdate).filter(WorkUpdate.ticket_id == ticket_id)
    if current_user.role == "user":
        query = query.filter(WorkUpdate.is_visible_to_user == True)
    updates = query.order_by(WorkUpdate.created_at.desc()).all()
    return updates


# --- FEATURE 3: Ticket Timeline & AI Summary ---

@app.get("/api/tickets/{ticket_id}/timeline")
async def ticket_timeline(ticket_id: str, db: Session = Depends(get_db)):
    timeline = get_ticket_timeline(ticket_id)
    if not timeline:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return timeline

@app.get("/api/tickets/{ticket_id}/ai-summary")
async def ticket_ai_summary(ticket_id: str, db: Session = Depends(get_db)):
    summary = generate_ai_summary(ticket_id)
    return {"summary": summary}


# --- FEATURE 5: CSV Export ---

@app.get("/api/export/tickets/csv")
async def export_tickets_csv(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    tickets = db.query(Ticket).order_by(Ticket.created_at.desc()).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Title", "Submitter", "Email", "Category", "Priority", "Status", "Agent", "Created At", "Resolved At", "Resolution (min)"])
    
    for t in tickets:
        writer.writerow([
            t.id[:8], t.title, t.submitter_name, t.submitter_email,
            t.category or "N/A", str(t.priority) if t.priority else "N/A",
            str(t.status), t.assigned_agent_name or "Unassigned",
            t.created_at.strftime("%Y-%m-%d %H:%M") if t.created_at else "",
            t.resolved_at.strftime("%Y-%m-%d %H:%M") if t.resolved_at else "",
            str(t.resolution_minutes or "")
        ])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=tickets_export_{datetime.utcnow().strftime('%Y%m%d')}.csv"}
    )


# --- FEATURE 6: Notifications ---

@app.get("/api/notifications")
async def get_notifications(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    notifications = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).order_by(Notification.created_at.desc()).limit(50).all()
    
    return [{
        "id": n.id,
        "message": n.message,
        "type": n.type,
        "ticket_id": n.ticket_id,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat() if n.created_at else None
    } for n in notifications]

@app.get("/api/notifications/unread-count")
async def get_unread_count(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    count = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).count()
    return {"count": count}

@app.patch("/api/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    notif = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == current_user.id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"status": "ok"}

@app.post("/api/notifications/mark-all-read")
async def mark_all_read(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).update({"is_read": True})
    db.commit()
    return {"status": "ok"}




@app.get("/api/analytics/sla-compliance")
async def get_sla_compliance(current_user: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    # Stub data
    return [
        {"category": "IT Support", "compliance_rate": 95, "target": 90},
        {"category": "Software Bug", "compliance_rate": 82, "target": 85},
        {"category": "Access Request", "compliance_rate": 100, "target": 95}
    ]

@app.get("/api/problem-records")
async def get_problem_records(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    # Returns problem records (tickets with many linked issues or recurring themes)
    return []

@app.post("/api/ai/clean-transcript")
async def clean_transcript(data: dict, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    # AI endpoint to clean up messy chat transcripts
    transcript = data.get("transcript", "")
    return {"cleaned_text": transcript} # Placeholder

@app.post("/api/ai/draft-kb/{ticket_id}")
async def create_kb_draft(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    # Get conversation history
    messages = db.query(ChatMessage).filter(ChatMessage.ticket_id == ticket_id).order_by(ChatMessage.created_at.asc()).all()
    transcript = ""
    for m in messages:
        sender = m.sender_name or ("AI" if m.is_bot else "User")
        transcript += f"{sender}: {m.message}\n"
    
    ticket_ctx = {
        "title": ticket.title,
        "description": ticket.description,
        "category": ticket.category
    }
    
    draft = generate_kb_draft(ticket_ctx, transcript)
    return draft

class KBPublishItem(BaseModel):
    question: str
    answer: str
    category: str
    keywords: List[str]

@app.post("/api/kb/publish")
async def publish_kb_article(item: KBPublishItem, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin)):
    success = add_to_knowledge_base(item.dict())
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update knowledge base")
    return {"status": "success", "message": "Article published"}

# ============================================================
# AGENT PORTAL — ENHANCED ENDPOINTS
# ============================================================

@app.get("/api/agent/dashboard-stats")
def get_agent_dashboard_stats(db: Session = Depends(get_db), current_user: User = Depends(require_role("agent", "admin"))):
    from sqlalchemy import func
    from datetime import datetime, timedelta

    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Base query for assigned tickets
    base_query = db.query(Ticket).filter(
        (Ticket.assigned_to_id == current_user.id) | (Ticket.assigned_agent_name == current_user.name)
    )

    assigned = base_query.count()
    open_t = base_query.filter(Ticket.status == StatusEnum.PENDING).count()
    in_progress = base_query.filter(Ticket.status == StatusEnum.PROCESSING).count()
    resolved = base_query.filter(Ticket.status == StatusEnum.RESOLVED).count()
    escalated = base_query.filter(Ticket.status == StatusEnum.ESCALATED).count()
    high_priority = base_query.filter(Ticket.priority == "High").count()
    
    # "waiting_for_user" is handled via processing status + internal notes typically, but we can query by a custom status string if it overrides SQLEnum. 
    # For now, let's treat "waiting_for_user" as a state that might be captured in department/category or custom fields. Let's just track it by status if we add it.
    
    # Today's closed tickets
    today_closed = base_query.filter(Ticket.status == StatusEnum.RESOLVED, Ticket.resolved_at >= today_start).count()

    return {
        "assigned": assigned,
        "open": open_t,
        "in_progress": in_progress,
        "resolved": resolved,
        "high_priority": high_priority,
        "escalated": escalated,
        "today_closed": today_closed,
        "pending_user": 0 # Feature placeholder
    }

@app.get("/api/agent/my-tickets")
def get_agent_my_tickets(
    search: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    department: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent", "admin"))
):
    query = db.query(Ticket).filter(
        (Ticket.assigned_to_id == current_user.id) | (Ticket.assigned_agent_name == current_user.name)
    )

    if search:
        query = query.filter((Ticket.title.ilike(f"%{search}%")) | (Ticket.id.ilike(f"%{search}%")) | (Ticket.submitter_name.ilike(f"%{search}%")))
    if status:
        query = query.filter(Ticket.status == status)
    if priority:
        query = query.filter(Ticket.priority == priority)
    if department:
        query = query.filter(Ticket.department == department)

    tickets = query.order_by(Ticket.created_at.desc()).all()
    # Simple SLA deadline computation overlay
    result = []
    sla_limits = {"High": 4, "Medium": 24, "Low": 72}
    now = datetime.utcnow()
    
    for t in tickets:
        sla_hours = sla_limits.get(str(t.priority).replace("PriorityEnum.", "").replace("Priority.", ""), 24)
        deadline = t.created_at + timedelta(hours=sla_hours) if t.created_at else now
        is_overdue = now > deadline and t.status != StatusEnum.RESOLVED
        
        result.append({
            "id": t.id,
            "title": t.title,
            "submitter_name": t.submitter_name,
            "submitter_email": t.submitter_email,
            "category": t.category,
            "priority": str(t.priority).replace("PriorityEnum.", "").replace("Priority.", "") if t.priority else None,
            "status": str(t.status).replace("StatusEnum.", ""),
            "department": t.department,
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "sla_deadline": deadline.isoformat(),
            "is_overdue": is_overdue
        })
    return result

@app.get("/api/agent/performance")
def get_agent_performance(db: Session = Depends(get_db), current_user: User = Depends(require_role("agent", "admin"))):
    from sqlalchemy import func
    base_query = db.query(Ticket).filter(
        (Ticket.assigned_to_id == current_user.id) | (Ticket.assigned_agent_name == current_user.name)
    )
    total_resolved = base_query.filter(Ticket.status == StatusEnum.RESOLVED).count()
    total_pending = base_query.filter(Ticket.status != StatusEnum.RESOLVED).count()
    avg_res_time = db.query(func.avg(Ticket.resolution_minutes)).filter(
        (Ticket.assigned_to_id == current_user.id) | (Ticket.assigned_agent_name == current_user.name),
        Ticket.status == StatusEnum.RESOLVED,
        Ticket.resolution_minutes != None
    ).scalar() or 0
    avg_csat = db.query(func.avg(Ticket.sentiment_score)).filter(
        (Ticket.assigned_to_id == current_user.id) | (Ticket.assigned_agent_name == current_user.name),
        Ticket.sentiment_score != None
    ).scalar() or 0

    return {
        "total_resolved": total_resolved,
        "total_pending": total_pending,
        "avg_resolution_hours": round(avg_res_time / 60, 1),
        "customer_satisfaction": round(avg_csat * 100, 1) # simple scaling
    }

# ============================================================
# ADMIN PORTAL — ENHANCED ENDPOINTS
# ============================================================

# ---- 1. DASHBOARD STATS ----
@app.get("/api/admin/dashboard-stats")
def get_admin_dashboard_stats(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func
    from datetime import timedelta

    now = datetime.utcnow()
    sla_hours = {"High": 4, "Medium": 24, "Low": 72}

    total = db.query(func.count(Ticket.id)).scalar() or 0
    open_t = db.query(func.count(Ticket.id)).filter(Ticket.status == StatusEnum.PENDING).scalar() or 0
    in_progress = db.query(func.count(Ticket.id)).filter(Ticket.status == StatusEnum.PROCESSING).scalar() or 0
    resolved = db.query(func.count(Ticket.id)).filter(Ticket.status == StatusEnum.RESOLVED).scalar() or 0
    escalated = db.query(func.count(Ticket.id)).filter(Ticket.status == StatusEnum.ESCALATED).scalar() or 0
    high_priority = db.query(func.count(Ticket.id)).filter(Ticket.priority == "High").scalar() or 0
    total_agents = db.query(func.count(User.id)).filter(User.role == "agent", User.is_active == True).scalar() or 0
    total_users = db.query(func.count(User.id)).filter(User.role == "user").scalar() or 0

    # Overdue = non-resolved tickets older than their SLA window
    all_open = db.query(Ticket).filter(Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING, StatusEnum.ESCALATED])).all()
    overdue = 0
    for t in all_open:
        if t.created_at:
            hours_limit = sla_hours.get(str(t.priority).replace("PriorityEnum.", "").replace("Priority.", ""), 24)
            age_hours = (now - t.created_at).total_seconds() / 3600
            if age_hours > hours_limit:
                overdue += 1

    return {
        "total": total,
        "open": open_t,
        "in_progress": in_progress,
        "resolved": resolved,
        "escalated": escalated,
        "high_priority": high_priority,
        "overdue": overdue,
        "total_agents": total_agents,
        "total_users": total_users,
        "resolution_rate": round((resolved / total * 100), 1) if total > 0 else 0,
    }


# ---- 2. USER MANAGEMENT ----
@app.get("/api/admin/users")
def list_all_users(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func
    users = db.query(User).filter(User.role == "user").order_by(User.created_at.desc()).all()
    result = []
    for u in users:
        ticket_count = db.query(func.count(Ticket.id)).filter(Ticket.user_id == u.id).scalar() or 0
        result.append({
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "department": u.department or "N/A",
            "is_active": u.is_active,
            "ticket_count": ticket_count,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        })
    return result


class UserStatusUpdate(BaseModel):
    is_active: bool

@app.patch("/api/admin/users/{user_id}/status")
def toggle_user_status(user_id: str, payload: UserStatusUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = payload.is_active
    db.commit()
    return {"id": user.id, "is_active": user.is_active, "message": "Status updated"}


class ResetPasswordPayload(BaseModel):
    new_password: str

@app.patch("/api/admin/users/{user_id}/reset-password")
def reset_user_password(user_id: str, payload: ResetPasswordPayload, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.hashed_password = get_password_hash(payload.new_password)
    db.commit()
    return {"message": "Password reset successfully"}


# ---- 3. AGENT MANAGEMENT ----
@app.get("/api/admin/agents")
def list_all_agents(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func
    agents = db.query(User).filter(User.role == "agent").order_by(User.created_at.desc()).all()
    result = []
    for a in agents:
        open_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == a.id,
            Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING, StatusEnum.ESCALATED])
        ).scalar() or 0
        resolved_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == a.id,
            Ticket.status == StatusEnum.RESOLVED
        ).scalar() or 0
        avg_minutes = db.query(func.avg(Ticket.resolution_minutes)).filter(
            Ticket.assigned_to_id == a.id,
            Ticket.resolution_minutes != None
        ).scalar() or 0
        result.append({
            "id": a.id,
            "name": a.name,
            "email": a.email,
            "department": a.department or "General",
            "employee_id": a.employee_id or "N/A",
            "is_active": a.is_active,
            "open_count": open_count,
            "resolved_count": resolved_count,
            "avg_resolution_hours": round((avg_minutes or 0) / 60, 1),
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })
    return result


class AgentUpdatePayload(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    employee_id: Optional[str] = None

@app.patch("/api/admin/agents/{agent_id}")
def update_agent(agent_id: str, payload: AgentUpdatePayload, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    agent = db.query(User).filter(User.id == agent_id, User.role == "agent").first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if payload.name: agent.name = payload.name
    if payload.department: agent.department = payload.department
    if payload.employee_id: agent.employee_id = payload.employee_id
    db.commit()
    db.refresh(agent)
    return {"id": agent.id, "name": agent.name, "department": agent.department, "message": "Agent updated"}


class AgentStatusPayload(BaseModel):
    is_active: bool

@app.patch("/api/admin/agents/{agent_id}/status")
def toggle_agent_status(agent_id: str, payload: AgentStatusPayload, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    agent = db.query(User).filter(User.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    agent.is_active = payload.is_active
    db.commit()
    return {"id": agent.id, "is_active": agent.is_active, "message": "Agent status updated"}


# ---- 4. AI SUGGESTIONS ----
@app.get("/api/admin/ai-suggestions")
def get_ai_suggestions(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    # Return tickets that have AI-generated data that hasn't been manually overridden (assigned but pending review)
    tickets = db.query(Ticket).filter(
        Ticket.category != None,
        Ticket.priority != None,
        Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING, StatusEnum.ESCALATED])
    ).order_by(Ticket.created_at.desc()).limit(50).all()

    result = []
    for t in tickets:
        result.append({
            "id": t.id,
            "title": t.title,
            "submitter_name": t.submitter_name,
            "ai_category": t.category,
            "ai_priority": str(t.priority).replace("PriorityEnum.", "").replace("Priority.", "") if t.priority else None,
            "ai_suggested_agent": t.assigned_agent_name,
            "status": str(t.status),
            "urgency_score": t.urgency_score,
            "ai_response_preview": (t.ai_response or "")[:200] if t.ai_response else "",
            "created_at": t.created_at.isoformat() if t.created_at else None,
        })
    return result


class AIApprovePayload(BaseModel):
    pass

@app.post("/api/admin/tickets/{ticket_id}/approve-ai")
def approve_ai_suggestion(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    # Mark as approved by updating status to processing if still pending
    if ticket.status == StatusEnum.PENDING:
        ticket.status = StatusEnum.PROCESSING
        db.commit()
    return {"message": "AI suggestion approved", "ticket_id": ticket_id}


class AIOverridePayload(BaseModel):
    category: Optional[str] = None
    priority: Optional[str] = None
    agent_id: Optional[str] = None

@app.post("/api/admin/tickets/{ticket_id}/override-ai")
def override_ai_suggestion(ticket_id: str, payload: AIOverridePayload, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if payload.category:
        ticket.category = payload.category
    if payload.priority:
        from backend.models import PriorityEnum
        try:
            ticket.priority = PriorityEnum(payload.priority)
        except ValueError:
            pass
    if payload.agent_id:
        agent = db.query(User).filter(User.id == payload.agent_id).first()
        if agent:
            ticket.assigned_to_id = agent.id
            ticket.assigned_agent_name = agent.name
    ticket.status = StatusEnum.PROCESSING
    db.commit()
    return {"message": "AI override applied", "ticket_id": ticket_id}


# ---- 5. REPORTS ----
@app.get("/api/admin/reports/monthly")
def get_monthly_report(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func, extract
    from datetime import timedelta

    result = []
    now = datetime.utcnow()
    for i in range(11, -1, -1):
        target = now - timedelta(days=i * 30)
        month_str = target.strftime("%b %Y")
        count = db.query(func.count(Ticket.id)).filter(
            extract("year", Ticket.created_at) == target.year,
            extract("month", Ticket.created_at) == target.month
        ).scalar() or 0
        resolved_count = db.query(func.count(Ticket.id)).filter(
            extract("year", Ticket.created_at) == target.year,
            extract("month", Ticket.created_at) == target.month,
            Ticket.status == StatusEnum.RESOLVED
        ).scalar() or 0
        result.append({"month": month_str, "total": count, "resolved": resolved_count})
    return result


@app.get("/api/admin/reports/department")
def get_department_report(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func
    dept_data = db.query(
        Ticket.department,
        func.count(Ticket.id).label("total"),
        func.sum((Ticket.status == StatusEnum.RESOLVED).cast(db.bind.dialect.type_descriptor(None) if False else __import__("sqlalchemy").Integer)).label("resolved")
    ).group_by(Ticket.department).all()

    result = []
    for dept, total, resolved in dept_data:
        open_count = db.query(func.count(Ticket.id)).filter(
            Ticket.department == dept,
            Ticket.status != StatusEnum.RESOLVED
        ).scalar() or 0
        result.append({
            "department": dept or "Unclassified",
            "total": total,
            "open": open_count,
        })
    return result


@app.get("/api/admin/reports/sla")
def get_sla_report(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func
    sla_limits = {"High": 4, "Medium": 24, "Low": 72}

    result = []
    for priority, limit_hours in sla_limits.items():
        total = db.query(func.count(Ticket.id)).filter(
            Ticket.priority == priority
        ).scalar() or 0
        within_sla = db.query(func.count(Ticket.id)).filter(
            Ticket.priority == priority,
            Ticket.status == StatusEnum.RESOLVED,
            Ticket.resolution_minutes <= limit_hours * 60
        ).scalar() or 0
        breached = db.query(func.count(Ticket.id)).filter(
            Ticket.priority == priority,
            Ticket.status == StatusEnum.RESOLVED,
            Ticket.resolution_minutes > limit_hours * 60
        ).scalar() or 0
        compliance = round((within_sla / max(within_sla + breached, 1)) * 100, 1)
        result.append({
            "priority": priority,
            "sla_hours": limit_hours,
            "total": total,
            "within_sla": within_sla,
            "breached": breached,
            "compliance_rate": compliance,
        })
    return result


# ---- 6. KNOWLEDGE BASE MANAGEMENT ----
class KBArticleCreate(BaseModel):
    title: str
    question: str
    answer: str
    category: Optional[str] = "General"
    keywords: Optional[str] = ""

class KBArticleUpdate(BaseModel):
    title: Optional[str] = None
    question: Optional[str] = None
    answer: Optional[str] = None
    category: Optional[str] = None
    keywords: Optional[str] = None
    is_active: Optional[bool] = None

@app.get("/api/kb/articles")
def list_kb_articles(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin", "agent"))):
    articles = db.query(KBArticle).order_by(KBArticle.created_at.desc()).all()
    return [{
        "id": a.id, "title": a.title, "question": a.question, "answer": a.answer,
        "category": a.category, "keywords": a.keywords, "is_active": a.is_active,
        "created_by": a.created_by,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    } for a in articles]

@app.post("/api/kb/articles", status_code=201)
def create_kb_article(payload: KBArticleCreate, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin", "agent"))):
    is_active = True if current_user.role == "admin" else False
    article = KBArticle(
        title=payload.title,
        question=payload.question,
        answer=payload.answer,
        category=payload.category,
        keywords=payload.keywords,
        created_by=current_user.name,
        is_active=is_active
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    # Only push to vector KB if active
    if is_active:
        try:
            add_to_knowledge_base({
                "question": payload.question,
                "answer": payload.answer,
                "category": payload.category or "General",
                "keywords": payload.keywords.split(",") if payload.keywords else []
            })
        except Exception as e:
            print(f"KB vector push error (non-fatal): {e}")
    return {"id": article.id, "title": article.title, "message": "Article created. Pending admin approval." if not is_active else "Article created"}

@app.put("/api/kb/articles/{article_id}")
def update_kb_article(article_id: str, payload: KBArticleUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    article = db.query(KBArticle).filter(KBArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    if payload.title is not None: article.title = payload.title
    if payload.question is not None: article.question = payload.question
    if payload.answer is not None: article.answer = payload.answer
    if payload.category is not None: article.category = payload.category
    if payload.keywords is not None: article.keywords = payload.keywords
    if payload.is_active is not None: article.is_active = payload.is_active
    db.commit()
    return {"id": article.id, "message": "Article updated"}

@app.delete("/api/kb/articles/{article_id}")
def delete_kb_article(article_id: str, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    article = db.query(KBArticle).filter(KBArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    db.delete(article)
    db.commit()
    return {"message": "Article deleted"}


# ---- 7. SYSTEM SETTINGS ----
DEFAULT_SETTINGS = {
    "sla_high_hours": "4",
    "sla_medium_hours": "24",
    "sla_low_hours": "72",
    "departments": "Network Team,Hardware Team,Software Team,Security Team,IT Support",
    "ticket_categories": "Hardware,Software,Network,Access Request,Security,General",
    "escalation_threshold_hours": "48",
    "max_tickets_per_agent": "10",
    "mail_notifications_enabled": "true",
    "auto_assign_enabled": "true",
}

@app.get("/api/admin/settings")
def get_system_settings(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    settings = {}
    for key, default_val in DEFAULT_SETTINGS.items():
        row = db.query(SystemSettings).filter(SystemSettings.key == key).first()
        settings[key] = row.value if row else default_val
    return settings

@app.post("/api/admin/settings")
def save_system_settings(payload: dict, db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    for key, value in payload.items():
        row = db.query(SystemSettings).filter(SystemSettings.key == key).first()
        if row:
            row.value = str(value)
        else:
            db.add(SystemSettings(key=key, value=str(value)))
    db.commit()
    return {"message": "Settings saved successfully"}


# ---- 8. ADMIN ALERTS (Notifications Center) ----
@app.get("/api/admin/alerts")
def get_admin_alerts(db: Session = Depends(get_db), current_user: User = Depends(require_role("admin"))):
    from sqlalchemy import func
    from datetime import timedelta

    alerts = []
    now = datetime.utcnow()

    # Critical tickets (High priority + unresolved > 2 hours)
    critical = db.query(Ticket).filter(
        Ticket.priority == "High",
        Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING]),
        Ticket.created_at < now - timedelta(hours=2)
    ).all()
    for t in critical:
        age_h = round((now - t.created_at).total_seconds() / 3600, 1)
        alerts.append({
            "type": "critical",
            "icon": "🚨",
            "title": f"High Priority Ticket Unresolved ({age_h}h old)",
            "message": t.title,
            "ticket_id": t.id,
            "severity": "danger",
        })

    # SLA violations (any priority breaching their limit)
    sla_limits = {"High": 4, "Medium": 24, "Low": 72}
    for priority, limit_h in sla_limits.items():
        overdue = db.query(Ticket).filter(
            Ticket.priority == priority,
            Ticket.status != StatusEnum.RESOLVED,
            Ticket.created_at < now - timedelta(hours=limit_h)
        ).count()
        if overdue > 0:
            alerts.append({
                "type": "sla",
                "icon": "⏰",
                "title": f"SLA Breach: {overdue} {priority} priority ticket(s) overdue",
                "message": f"{priority} priority SLA is {limit_h}h. {overdue} ticket(s) have exceeded this.",
                "ticket_id": None,
                "severity": "warning",
            })

    # Agent overload (agents with > 10 open tickets)
    from sqlalchemy import func as sqlfunc
    agents = db.query(User).filter(User.role == "agent", User.is_active == True).all()
    for agent in agents:
        open_count = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_to_id == agent.id,
            Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING])
        ).scalar() or 0
        if open_count >= 8:
            alerts.append({
                "type": "overload",
                "icon": "👤",
                "title": f"Agent Overloaded: {agent.name}",
                "message": f"{agent.name} has {open_count} open tickets. Consider redistributing.",
                "ticket_id": None,
                "severity": "warning",
            })

    # Old unresolved tickets (> 7 days)
    very_old = db.query(func.count(Ticket.id)).filter(
        Ticket.status.in_([StatusEnum.PENDING, StatusEnum.PROCESSING]),
        Ticket.created_at < now - timedelta(days=7)
    ).scalar() or 0
    if very_old > 0:
        alerts.append({
            "type": "stale",
            "icon": "📅",
            "title": f"{very_old} Stale Ticket(s) (> 7 days old)",
            "message": "These tickets have been unresolved for over 7 days and may need attention.",
            "ticket_id": None,
            "severity": "info",
        })

    return {
        "alerts": alerts,
        "total_critical": sum(1 for a in alerts if a["type"] == "critical"),
        "total_sla": sum(1 for a in alerts if a["type"] == "sla"),
        "total_overload": sum(1 for a in alerts if a["type"] == "overload"),
    }






# ---- AGENT KB READ-ONLY ENDPOINT ----
@app.get("/api/agent/kb-articles")
def get_agent_kb_articles(
    search: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent", "admin"))
):
    """Agent read-only view of active knowledge base articles."""
    query = db.query(KBArticle).filter(KBArticle.is_active == True)
    if search:
        query = query.filter(
            (KBArticle.title.ilike(f"%{search}%")) |
            (KBArticle.question.ilike(f"%{search}%")) |
            (KBArticle.answer.ilike(f"%{search}%")) |
            (KBArticle.keywords.ilike(f"%{search}%"))
        )
    if category:
        query = query.filter(KBArticle.category == category)
    articles = query.order_by(KBArticle.updated_at.desc()).all()
    return [{
        "id": a.id, "title": a.title, "question": a.question, "answer": a.answer,
        "category": a.category, "keywords": a.keywords,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    } for a in articles]


# ---- AGENT ESCALATION ENDPOINT ----
class AgentEscalatePayload(BaseModel):
    reason: str

@app.post("/api/agent/tickets/{ticket_id}/escalate")
async def agent_escalate_ticket(
    ticket_id: str,
    payload: AgentEscalatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent", "admin"))
):
    """Agent escalates a ticket with a mandatory reason."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    old_status = ticket.status
    ticket.status = StatusEnum.ESCALATED
    ticket.updated_at = datetime.utcnow()

    # Log as an internal work update
    update = WorkUpdate(
        ticket_id=ticket_id,
        agent_id=current_user.id,
        agent_name=current_user.name,
        update_type="escalation",
        content=f"Escalated by {current_user.name}. Reason: {payload.reason}",
        is_visible_to_user=True
    )
    db.add(update)
    db.commit()
    db.refresh(ticket)

    # Broadcast status change
    try:
        await manager.broadcast_to_ticket(ticket_id, {
            "type": "ticket_escalated",
            "sender_name": "System",
            "sender_role": "system",
            "content": f"⚠️ Ticket escalated by {current_user.name}. Reason: {payload.reason}",
            "is_ai": False,
            "timestamp": datetime.utcnow().isoformat(),
        })
    except Exception as e:
        print(f"Broadcast error (non-fatal): {e}")

    # Notify admins
    try:
        admins = db.query(User).filter(User.role == "admin").all()
        for admin in admins:
            notif = Notification(
                user_id=admin.id,
                message=f"Ticket '{ticket.title}' escalated by {current_user.name}. Reason: {payload.reason}",
                type="warning",
                ticket_id=ticket_id
            )
            db.add(notif)
        db.commit()
    except Exception as e:
        print(f"Escalation notification error (non-fatal): {e}")

    return {"message": "Ticket escalated", "ticket_id": ticket_id}


# ---- AGENT INTERNAL NOTES (via WorkUpdate) ----
@app.post("/api/agent/tickets/{ticket_id}/internal-note")
async def post_internal_note(
    ticket_id: str,
    payload: WorkUpdateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("agent", "admin"))
):
    """Post an internal note (work update) to a ticket."""
    update = WorkUpdate(
        ticket_id=ticket_id,
        agent_id=current_user.id,
        agent_name=current_user.name,
        update_type=payload.update_type or "note",
        content=payload.content,
        is_visible_to_user=payload.is_visible_to_user
    )
    db.add(update)
    db.commit()
    db.refresh(update)
    return {"id": update.id, "message": "Note added"}


# -------- STATIC FILES (must be last, after all API routes) --------
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if not os.path.exists(frontend_path):
    os.makedirs(frontend_path, exist_ok=True)
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
