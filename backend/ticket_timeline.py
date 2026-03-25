"""
Ticket Timeline & AI Summary module.
Builds a structured timeline of the ticket lifecycle and generates AI summaries.
"""
from datetime import datetime
from backend.database import SessionLocal
from backend.models import Ticket, ChatMessage, WorkUpdate


def get_ticket_timeline(ticket_id: str) -> list:
    """Build a chronological timeline of events for a ticket."""
    db = SessionLocal()
    try:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return []

        timeline = []

        # 1. Ticket Created
        timeline.append({
            "event": "ticket_created",
            "title": "Ticket Submitted",
            "description": f"'{ticket.title}' was submitted by {ticket.submitter_name}",
            "icon": "📝",
            "timestamp": ticket.created_at.isoformat() if ticket.created_at else None,
            "status": "completed"
        })

        # 2. AI Analysis (category)
        if ticket.category:
            timeline.append({
                "event": "ai_categorized",
                "title": "AI Categorization",
                "description": f"Classified as '{ticket.category}'",
                "icon": "🤖",
                "timestamp": ticket.created_at.isoformat() if ticket.created_at else None,
                "status": "completed"
            })

        # 3. Priority Assessment
        if ticket.priority:
            timeline.append({
                "event": "priority_assessed",
                "title": "Priority Assessment",
                "description": f"Priority set to '{ticket.priority}'",
                "icon": "⚡",
                "timestamp": ticket.created_at.isoformat() if ticket.created_at else None,
                "status": "completed"
            })

        # 4. Agent Assignment
        if ticket.assigned_agent_name:
            timeline.append({
                "event": "agent_assigned",
                "title": "Agent Assigned",
                "description": f"Assigned to {ticket.assigned_agent_name}",
                "icon": "👤",
                "timestamp": ticket.updated_at.isoformat() if ticket.updated_at else None,
                "status": "completed"
            })

        # 5. Work Updates
        work_updates = db.query(WorkUpdate).filter(WorkUpdate.ticket_id == ticket_id).order_by(WorkUpdate.created_at.asc()).all()
        for wu in work_updates:
            timeline.append({
                "event": "work_update",
                "title": f"Update by {wu.agent_name}",
                "description": wu.content[:150],
                "icon": "💬",
                "timestamp": wu.created_at.isoformat() if wu.created_at else None,
                "status": "completed"
            })

        # 6. Resolution or Escalation
        if ticket.status == "resolved":
            timeline.append({
                "event": "ticket_resolved",
                "title": "Ticket Resolved",
                "description": "Issue was resolved" + (f" in {ticket.resolution_minutes} min" if ticket.resolution_minutes else ""),
                "icon": "✅",
                "timestamp": ticket.resolved_at.isoformat() if ticket.resolved_at else None,
                "status": "completed"
            })
        elif ticket.status == "escalated":
            timeline.append({
                "event": "ticket_escalated",
                "title": "Escalated to " + (ticket.department or "Support Team"),
                "description": "AI could not resolve — routed to human agents",
                "icon": "🔺",
                "timestamp": ticket.resolved_at.isoformat() if ticket.resolved_at else None,
                "status": "completed"
            })
        else:
            timeline.append({
                "event": "in_progress",
                "title": "In Progress",
                "description": f"Current status: {ticket.status}",
                "icon": "⏳",
                "timestamp": None,
                "status": "active"
            })

        return timeline
    finally:
        db.close()


def generate_ai_summary(ticket_id: str) -> str:
    """Generate a concise AI summary of the ticket lifecycle."""
    db = SessionLocal()
    try:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return "Ticket not found."

        # Build context for LLM
        messages = db.query(ChatMessage).filter(ChatMessage.ticket_id == ticket_id).order_by(ChatMessage.created_at.asc()).limit(10).all()
        chat_excerpt = ""
        for m in messages:
            role = "AI" if m.is_bot else "User"
            chat_excerpt += f"{role}: {m.message[:100]}\n"

        from backend.agents import llm
        prompt = f"""Summarize this support ticket in 2-3 sentences. Be concise and professional.

Ticket: {ticket.title}
Category: {ticket.category}
Priority: {ticket.priority}
Status: {ticket.status}
Description: {ticket.description[:300]}
AI Response: {(ticket.ai_response or '')[:300]}
{"Chat Excerpt:" + chr(10) + chat_excerpt if chat_excerpt else ""}
Assigned Agent: {ticket.assigned_agent_name or 'None'}
Resolution Time: {ticket.resolution_minutes or 'N/A'} minutes

Return only a JSON object: {{"summary": "your summary here"}}"""

        try:
            response = llm.invoke(prompt)
            import json
            text = response.content.strip()
            if text.startswith("```"):
                text = text.split("```")[1].replace("json", "").strip()
            parsed = json.loads(text)
            return parsed.get("summary", text)
        except Exception:
            # Fallback to a template summary
            parts = [f"Ticket '{ticket.title}' was submitted by {ticket.submitter_name}."]
            if ticket.category:
                parts.append(f"It was categorized as '{ticket.category}' with {ticket.priority} priority.")
            if ticket.status == "resolved":
                parts.append(f"The issue was resolved" + (f" in {ticket.resolution_minutes} minutes." if ticket.resolution_minutes else "."))
            elif ticket.status == "escalated":
                parts.append(f"The ticket was escalated to {ticket.department or 'the support team'}.")
            else:
                parts.append(f"Current status: {ticket.status}.")
            return " ".join(parts)
    finally:
        db.close()
