import uuid
import os
import io
import csv
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from typing import List, Optional, Any
from datetime import datetime, timedelta
from pydantic import BaseModel

from backend.database import init_db, get_db, seed_admin
from backend.models import Ticket, StatusEnum, User, ChatMessage, Task, WorkUpdate, Notification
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
    
    if user.role in ["agent", "admin"] and not user.employee_id:
        raise HTTPException(status_code=400, detail="Employee ID is required for staff roles")
        
    hashed_password = get_password_hash(user.password)
    employee_id = user.employee_id.strip() if user.employee_id else None

    db_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hashed_password,
        role=user.role,
        employee_id=employee_id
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
        "employee_id": db_user.employee_id,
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
def get_all_tickets(db: Session = Depends(get_db)):
    tickets = db.query(Ticket).order_by(Ticket.created_at.desc()).all()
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

    allowed = {"pending", "processing", "escalated", "resolved"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid status value")

    old_status = ticket.status
    ticket.status = payload.status
    ticket.updated_at = datetime.utcnow()
    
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
        agent = db.query(User).filter(User.id == request.agent_id).first()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        ticket.assigned_to_id = agent.id
        ticket.assigned_agent_name = agent.name
    else:
        raise HTTPException(status_code=403, detail="Not authorized")
    db.commit()
    db.refresh(ticket)
    await manager.broadcast_to_ticket(ticket_id, {
        "type": "ticket_assigned",
        "agent_name": ticket.assigned_agent_name,
        "message": f"Ticket assigned to {ticket.assigned_agent_name}"
    })

    # Send email to assigned agent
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

        # Send recent history
        recent_msgs = (
            db.query(ChatMessage)
            .filter(ChatMessage.ticket_id == ticket_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(20)
            .all()
        )

        for msg in recent_msgs:
            msg_payload = {
                "id": msg.id,
                "sender_name": user.name if not msg.is_bot else "AI Agent",
                "sender_role": "ai" if msg.is_bot else user.role,
                "content": msg.message,
                "is_ai": bool(msg.is_bot),
                "timestamp": msg.created_at.isoformat() if msg.created_at else None,
            }
            await manager.send_personal(websocket, msg_payload)

        existing_count = db.query(ChatMessage).filter(ChatMessage.ticket_id == ticket_id).count()
        if existing_count == 0:
            ticket_ctx = {"title": ticket.title, "category": ticket.category, "priority": ticket.priority, "status": ticket.status, "description": ticket.description, "ai_response": ticket.ai_response}
            greeting = generate_greeting_message(ticket_ctx, user.name)
            greet_msg = ChatMessage(id=str(uuid.uuid4()), ticket_id=ticket_id, sender_name="AI Agent", sender_role="ai", content=greeting, is_ai=True, timestamp=datetime.utcnow())
            db.add(greet_msg)
            db.commit()
            await manager.broadcast_to_ticket(ticket_id, {"sender_name": "AI Agent", "sender_role": "ai", "content": greeting, "is_ai": True, "timestamp": datetime.utcnow().isoformat()})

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

                # Save user message
                user_msg = ChatMessage(
                    ticket_id=ticket_id,
                    user_id=user.id,
                    message=content,
                    is_bot=False,
                    created_at=datetime.utcnow(),
                )
                db.add(user_msg)
                db.commit()
                db.refresh(user_msg)

                user_payload = {
                    "id": user_msg.id,
                    "sender_name": user.name,
                    "sender_role": user.role,
                    "content": content,
                    "is_ai": False,
                    "timestamp": user_msg.created_at.isoformat() if user_msg.created_at else None,
                }
                await manager.broadcast_to_ticket(ticket_id, user_payload)

                # Generate AI Whisper for agents (if it's a user message)
                if user.role == "user":
                    ticket_ctx = {"title": ticket.title, "category": ticket.category, "priority": ticket.priority}
                    whisper = generate_agent_whisper(ticket_ctx, content)
                    await manager.broadcast_to_ticket(ticket_id, {
                        "type": "whisper",
                        "whisper": whisper,
                        "timestamp": datetime.utcnow().isoformat()
                    })

                intent_result = analyze_user_reply_intent(content)
                intent = intent_result.get("intent", "unclear")

                if intent == "resolved":
                    ticket.status = "resolved"
                    ticket.resolved_at = datetime.utcnow()
                    db.commit()
                    resolved_text = "That's great to hear! I'm glad your issue has been resolved. I'll close this ticket now. Feel free to open a new one if you need help in the future!"
                    res_msg = ChatMessage(id=str(uuid.uuid4()), ticket_id=ticket_id, sender_name="AI Agent", sender_role="ai", content=resolved_text, is_ai=True, timestamp=datetime.utcnow())
                    db.add(res_msg)
                    db.commit()
                    await manager.broadcast_to_ticket(ticket_id, {"sender_name": "AI Agent", "sender_role": "ai", "content": resolved_text, "is_ai": True, "timestamp": datetime.utcnow().isoformat(), "ticket_resolved": True})
                    continue

                is_update_req = detect_update_request(content)
                if is_update_req and ticket.assigned_to_id:
                    assigned_agent = db.query(User).filter(User.id == ticket.assigned_to_id).first()
                    if assigned_agent:
                        waiting_text = generate_waiting_message(assigned_agent.name)
                        wait_msg = ChatMessage(id=str(uuid.uuid4()), ticket_id=ticket_id, sender_name="AI Agent", sender_role="ai", content=waiting_text, is_ai=True, timestamp=datetime.utcnow())
                        db.add(wait_msg)
                        db.commit()
                        await manager.broadcast_to_ticket(ticket_id, {"sender_name": "AI Agent", "sender_role": "ai", "content": waiting_text, "is_ai": True, "timestamp": datetime.utcnow().isoformat(), "type": "waiting_for_agent"})
                        ping_text = generate_agent_ping_message({"title": ticket.title, "category": ticket.category, "priority": ticket.priority}, user.name)
                        await manager.broadcast_to_ticket(ticket_id, {"sender_name": "AI System", "sender_role": "system", "content": ping_text, "is_ai": True, "timestamp": datetime.utcnow().isoformat(), "type": "agent_ping", "target_agent_id": ticket.assigned_to_id})
                elif is_update_req and not ticket.assigned_to_id:
                    no_agent_text = "Your ticket hasn't been assigned to an agent yet. Our team will review it shortly. Let me know if I can help further!"
                    no_agent_msg = ChatMessage(id=str(uuid.uuid4()), ticket_id=ticket_id, sender_name="AI Agent", sender_role="ai", content=no_agent_text, is_ai=True, timestamp=datetime.utcnow())
                    db.add(no_agent_msg)
                    db.commit()
                    await manager.broadcast_to_ticket(ticket_id, {"sender_name": "AI Agent", "sender_role": "ai", "content": no_agent_text, "is_ai": True, "timestamp": datetime.utcnow().isoformat()})

                ticket_context = {
                    "category": ticket.category,
                    "priority": ticket.priority,
                    "description": ticket.description,
                    "ai_response": ticket.ai_response,
                }

                # Build history for AI
                history_msgs = (
                    db.query(ChatMessage)
                    .filter(ChatMessage.ticket_id == ticket_id)
                    .order_by(ChatMessage.created_at.asc())
                    .limit(10)
                    .all()
                )
                history = []
                for hm in history_msgs:
                    history.append({
                        "sender_role": "ai" if hm.is_bot else user.role,
                        "content": hm.message,
                    })

                ai_reply = ai_chat_response(ticket_id, content, history, ticket_context)

                ai_msg = ChatMessage(
                    ticket_id=ticket_id,
                    user_id=None,
                    message=ai_reply,
                    is_bot=True,
                    created_at=datetime.utcnow(),
                )
                db.add(ai_msg)
                db.commit()
                db.refresh(ai_msg)

                ai_payload = {
                    "id": ai_msg.id,
                    "sender_name": "AI Agent",
                    "sender_role": "ai",
                    "content": ai_reply,
                    "is_ai": True,
                    "timestamp": ai_msg.created_at.isoformat() if ai_msg.created_at else None,
                }
                await manager.broadcast_to_ticket(ticket_id, ai_payload)

                sentiment = analyze_sentiment(content)
                ticket.sentiment_score = sentiment.get("score")
                ticket.sentiment_label = sentiment.get("label")
                db.add(ticket)
                db.commit()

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
async def ai_whisper_chat(chat_request: dict, db: Session = Depends(get_db)):
    """General AI interaction for the floating Whisper Bot with ticket update awareness"""
    user_id = None
    user_name = "User"
    user_email = ""
    
    # Try to extract token from 'Authorization' field in body OR from headers
    token = None
    auth_header = chat_request.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        
    user_role = "user"
    if token:
        try:
            payload = decode_token(token)
            user_id = payload.get("sub")
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                user_name = user.name
                user_email = user.email.lower().strip()
                user_role = user.role
        except Exception as e:
            print(f"Whisper Auth Error: {e}")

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


@app.post("/api/admin/create-agent")
def create_agent(formData: UserCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Admin creates new agent"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can create agents")
    
    db_user = db.query(User).filter(User.email == formData.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = get_password_hash(formData.password)
    employee_id = formData.employee_id.strip() if formData.employee_id else None

    db_user = User(
        name=formData.name,
        email=formData.email,
        hashed_password=hashed_password,
        role="agent",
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


frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if not os.path.exists(frontend_path):
    os.makedirs(frontend_path, exist_ok=True)

# Serve frontend static files from the web root, with HTMLfallback enabled so
# that / and /login.html work directly without needing a redirect.
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
