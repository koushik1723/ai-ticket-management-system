from datetime import datetime
from backend.database import SessionLocal
from backend.models import Ticket, StatusEnum, PriorityEnum, User
from sqlalchemy import func
from backend.agents import (
    check_exact_match,
    analyze_ticket,
    assess_priority,
    find_solution,
    generate_auto_response,
    escalate_ticket,
)


def get_least_busy_agent(db, department: str) -> User:
    """Finds the agent in the given department with the fewest open tickets."""
    # Find all agents in this department
    # Note: Ticket.department often maps to similar User.department values
    query = db.query(User).filter(User.role == "agent")
    
    if department:
        # If the ticket department is "IT Support", we look for agents in "IT Support"
        # We use ilike for some fuzzy matching flexibility
        query = query.filter(User.department.ilike(f"%{department}%"))
    
    # Return the agent with the lowest count of open tickets
    return query.outerjoin(Ticket, User.id == Ticket.assigned_to_id)\
        .filter((Ticket.status != StatusEnum.RESOLVED) | (Ticket.id == None))\
        .group_by(User.id)\
        .order_by(func.count(Ticket.id).asc())\
        .first()

async def process_ticket(ticket_id: str):
    """
    Asynchronous orchestration pipeline that wires all AI agents together.
    """
    db = SessionLocal()
    try:
        # Fetch the ticket
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            print(f"Ticket {ticket_id} not found.")
            return

        # Mark as processing (using pending temporarily as it's the default, 
        # but logically it's in flight)
        
        # We need the user ticket details in a dict format for Agents 4 & 5
        ticket_data = {
            "title": ticket.title,
            "description": ticket.description,
            "submitter_name": ticket.submitter_name,
        }


        # -----------------------------------------------------------------
        # PRE-CHECK: EXACT MATCH
        # -----------------------------------------------------------------
        exact_match_result = check_exact_match(ticket.description)
        if exact_match_result.get("found"):
            ticket.category = "cached"  # Flagging it as an exact match short-circuit
            ticket.priority = PriorityEnum.LOW  # Fast/Exact solutions are usually low priority to resolve
            ticket.ai_response = exact_match_result.get("answer")
            ticket.status = StatusEnum.RESOLVED
            ticket.resolved_at = datetime.utcnow()
            db.commit()
            return  # Skip all other agents

        # -----------------------------------------------------------------
        # AGENT 1: TICKET ANALYZER
        # -----------------------------------------------------------------
        analysis = analyze_ticket(ticket.title, ticket.description)
        ticket.category = analysis.get("category", "IT Support")
        db.commit() # Save progress

        # -----------------------------------------------------------------
        # AGENT 2: PRIORITY ASSESSOR
        # -----------------------------------------------------------------
        priority_result = assess_priority(ticket.title, ticket.description, ticket.category)
        priority_val = priority_result.get("priority", "Medium")
        
        # Map string back to Enum
        try:
            ticket.priority = PriorityEnum(priority_val)
        except ValueError:
            ticket.priority = PriorityEnum.MEDIUM
            
        db.commit() # Save progress

        # -----------------------------------------------------------------
        # AGENT 3: SOLUTION FINDER (RAG)
        # -----------------------------------------------------------------
        solution_result = find_solution(ticket.title, ticket.description, ticket.category)
        
        # -----------------------------------------------------------------
        # BRANCHING: AGENT 4 OR AGENT 5
        # -----------------------------------------------------------------
        # -----------------------------------------------------------------
        # AGENT 5: Escalation Router
        # -----------------------------------------------------------------
        if not solution_result.get("found"):
            escalation_result = escalate_ticket(ticket_data, ticket.category)
            ticket.ai_response = escalation_result.get("response")
            ticket.department = escalation_result.get("department")
            ticket.status = StatusEnum.ESCALATED
            ticket.resolved_at = datetime.utcnow()
        else:
            # AGENT 4: Auto-Responder
            responder_result = generate_auto_response(ticket_data, solution_result.get("solution"))
            ticket.ai_response = responder_result.get("response")
            ticket.status = StatusEnum.RESOLVED
            ticket.resolved_at = datetime.utcnow()

        # Smart Routing: Always assign to least busy agent in the department
        dept = ticket.department or ticket.category or "IT Support"
        agent = get_least_busy_agent(db, dept)
        if agent:
            ticket.assigned_to_id = agent.id
            ticket.assigned_agent_name = agent.name

        # -----------------------------------------------------------------
        # AGENT 6: AI WHISPERER (PROACTIVE TIPS)
        # -----------------------------------------------------------------
        # We generate a "whisper" for the assigned agent if escalated
        if ticket.status == StatusEnum.ESCALATED:
            from backend.agents import generate_agent_whisper
            whisper_result = generate_agent_whisper(ticket_data, "user message placeholder") 
            # Note: Later we can pass the real latest user message
            ticket.whisper_suggestion = whisper_result.get("suggestion")
            ticket.sentiment_alert = whisper_result.get("sentiment")["label"] if isinstance(whisper_result.get("sentiment"), dict) else "neutral"
            
        # Calculate resolution time in minutes
        if ticket.resolved_at and ticket.created_at:
            time_diff = (ticket.resolved_at - ticket.created_at).total_seconds() / 60.0
            ticket.resolution_minutes = round(time_diff, 1)
        
        db.commit()


        # --- EMAIL NOTIFICATIONS ---
        from backend.email_service import send_ticket_resolved_email, send_ticket_escalated_email
        from backend.models import Notification
        
        if ticket.status == StatusEnum.RESOLVED:
            send_ticket_resolved_email(
                to_email=ticket.submitter_email,
                ticket_title=ticket.title,
                ticket_id=ticket_id,
                submitter_name=ticket.submitter_name,
                ai_response=ticket.ai_response or ""
            )
        elif ticket.status == StatusEnum.ESCALATED:
            send_ticket_escalated_email(
                to_email=ticket.submitter_email,
                ticket_title=ticket.title,
                ticket_id=ticket_id,
                submitter_name=ticket.submitter_name,
                department=ticket.department or ""
            )

        # Create notification for submitter
        if ticket.user_id:
            status_label = "resolved" if ticket.status == StatusEnum.RESOLVED else "escalated"
            notif = Notification(
                user_id=ticket.user_id,
                message=f"Your ticket '{ticket.title}' has been {status_label}.",
                type="success" if status_label == "resolved" else "warning",
                ticket_id=ticket_id
            )
            db.add(notif)
            
        # Notify assigned agent
        if ticket.assigned_to_id:
            agent_notif = Notification(
                user_id=ticket.assigned_to_id,
                message=f"Ticket '{ticket.title}' assigned to you ({ticket.status}).",
                type="assignment",
                ticket_id=ticket_id
            )
            db.add(agent_notif)
        
        db.commit()

    except Exception as e:
        print(f"PIPELINE CRITICAL ERROR on ticket {ticket_id}: {e}")
        db.rollback()
        # Fallback to escalation so the ticket isn't lost in limbo
        fallback_ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if fallback_ticket:
            fallback_ticket.status = StatusEnum.ESCALATED
            fallback_ticket.ai_response = "Our team has been notified and will contact you shortly."
            fallback_ticket.resolved_at = datetime.utcnow()
            db.commit()

    finally:
        db.close()


def get_ticket_stats() -> dict:
    """Queries DB returning total, resolved, pending, escalated, and avg resolution time."""
    db = SessionLocal()
    try:
        total = db.query(Ticket).count()
        resolved = db.query(Ticket).filter(Ticket.status == StatusEnum.RESOLVED).count()
        pending = db.query(Ticket).filter(Ticket.status == StatusEnum.PENDING).count()
        escalated = db.query(Ticket).filter(Ticket.status == StatusEnum.ESCALATED).count()

        # Calculate average resolution time in minutes
        resolved_tickets = db.query(Ticket).filter(
            Ticket.resolved_at.isnot(None)
        ).all()
        
        avg_minutes = 0.0
        if resolved_tickets:
            total_seconds = sum(
                (t.resolved_at - t.created_at).total_seconds() 
                for t in resolved_tickets
            )
            avg_minutes = (total_seconds / 60.0) / len(resolved_tickets)
            
        return {
            "total": total,
            "resolved": resolved,
            "pending": pending,
            "escalated": escalated,
            "avg_resolution_minutes": round(avg_minutes, 1)
        }
    except Exception as e:
        print(f"Stats calculation error: {e}")
        return {
            "total": 0, "resolved": 0, "pending": 0, 
            "escalated": 0, "avg_resolution_minutes": 0.0
        }
    finally:
        db.close()
