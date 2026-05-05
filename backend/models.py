import enum
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Boolean, ForeignKey, Float, Enum as SQLEnum
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class StatusEnum(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    RESOLVED = "resolved"
    ESCALATED = "escalated"

class PriorityEnum(str, enum.Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

class User(Base):
    __tablename__ = "users"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(200), nullable=False)
    role = Column(String(50), default="user", nullable=False)
    employee_id = Column(String(50), unique=True, nullable=True)
    department = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    submitter_name = Column(String(100), nullable=False)
    submitter_email = Column(String(100), nullable=False)
    
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    assigned_to_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    
    category = Column(String(100), nullable=True)
    priority = Column(SQLEnum(PriorityEnum), nullable=True)
    status = Column(SQLEnum(StatusEnum), default=StatusEnum.PENDING, nullable=False)
    ai_response = Column(Text, nullable=True)
    department = Column(String(100), nullable=True)
    
    assigned_agent_name = Column(String(100), nullable=True)
    urgency_score = Column(Float, default=0.0, nullable=True)
    sentiment_score = Column(Float, nullable=True)
    sentiment_label = Column(String(50), nullable=True)
    resolution_minutes = Column(Float, nullable=True)
    
    estimated_resolution_minutes = Column(Float, nullable=True)
    duplicate_of = Column(String(36), nullable=True)
    resolution_summary = Column(Text, nullable=True)
    subscribers = Column(Text, nullable=True) # Stored as comma-separated emails or JSON
    original_language = Column(String(50), default="en", nullable=True)

    # AI Whisperer & Live Bridge
    whisper_suggestion = Column(Text, nullable=True)
    sentiment_alert = Column(String(200), nullable=True)
    is_bridge_active = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    message = Column(Text, nullable=False)
    is_bot = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class ProblemRecord(Base):
    __tablename__ = "problem_records"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id = Column(String(36), ForeignKey("tickets.id"))
    description = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class Task(Base):
    __tablename__ = "tasks"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String, default="todo")
    assigned_to = Column(String, nullable=True)
    assigned_agent_name = Column(String, nullable=True)
    priority = Column(SQLEnum(PriorityEnum), default=PriorityEnum.MEDIUM)
    work_type = Column(String, default="Task")
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

class WorkUpdate(Base):
    __tablename__ = "work_updates"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False)
    agent_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    agent_name = Column(String, nullable=False)
    update_type = Column(String, default="progress")
    content = Column(Text, nullable=False)
    is_visible_to_user = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String, default="info")  # info, success, warning, assignment
    ticket_id = Column(String, nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class KBArticle(Base):
    __tablename__ = "kb_articles"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(300), nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    category = Column(String(100), nullable=True)
    keywords = Column(Text, nullable=True)  # JSON list stored as text
    is_active = Column(Boolean, default=True)
    created_by = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SystemSettings(Base):
    __tablename__ = "system_settings"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
