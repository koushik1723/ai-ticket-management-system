"""Assign existing tickets to agent@system.com"""
from backend.database import SessionLocal
from backend.models import User, Ticket

db = SessionLocal()

# Find the agent
agent = db.query(User).filter(User.email == "agent@system.com").first()
if not agent:
    print("Agent not found!")
    exit(1)

print(f"Agent: {agent.name} (ID: {agent.id})")

# Get all tickets
all_tickets = db.query(Ticket).all()
print(f"\nTotal tickets: {len(all_tickets)}")

# Assign unassigned tickets to the agent
unassigned = db.query(Ticket).filter(
    (Ticket.assigned_to_id == None) | (Ticket.assigned_agent_name == None)
).all()

print(f"Unassigned tickets: {len(unassigned)}")

for t in unassigned:
    t.assigned_to_id = agent.id
    t.assigned_agent_name = agent.name
    print(f"  Assigned: {t.title} ({t.status})")

# Also assign some already-assigned tickets if there are no unassigned ones
if len(unassigned) == 0:
    print("No unassigned tickets. Reassigning all tickets to agent...")
    for t in all_tickets:
        t.assigned_to_id = agent.id
        t.assigned_agent_name = agent.name
        print(f"  Assigned: {t.title} ({t.status})")

db.commit()
print(f"\nDone! All applicable tickets assigned to {agent.name}")
