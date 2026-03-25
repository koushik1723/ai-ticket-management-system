from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime
from backend.models import StatusEnum, PriorityEnum

class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    role: Optional[str] = "user"
    employee_id: Optional[str] = None
    department: Optional[str] = None

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    role: str
    employee_id: Optional[str] = None
    department: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    id: Optional[str] = None
    role: Optional[str] = None

class TicketCreate(BaseModel):
    title: str = Field(..., max_length=200)
    description: str
    submitter_name: str
    submitter_email: str

class TicketResponse(BaseModel):
    id: str
    title: str
    description: str
    submitter_name: str
    submitter_email: str
    category: Optional[str] = None
    priority: Optional[PriorityEnum] = None
    status: StatusEnum
    ai_response: Optional[str] = None
    department: Optional[str] = None
    user_id: Optional[str] = None
    assigned_to_id: Optional[str] = None
    assigned_agent_name: Optional[str] = None # Alias used in some frontend parts
    urgency_score: Optional[float] = None
    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None
    resolution_minutes: Optional[float] = None
    estimated_resolution_minutes: Optional[float] = None
    duplicate_of: Optional[str] = None
    resolution_summary: Optional[str] = None
    subscribers: Optional[str] = None
    original_language: Optional[str] = None

    # New Differentiators
    whisper_suggestion: Optional[str] = None
    sentiment_alert: Optional[str] = None
    is_bridge_active: bool = False

    created_at: datetime
    updated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class AgentResult(BaseModel):
    category: Optional[str] = None
    priority: Optional[PriorityEnum] = None
    status: StatusEnum
    ai_response: Optional[str] = None
    department: Optional[str] = None
    confidence_score: float = 0.0

class StatsResponse(BaseModel):
    total: int
    resolved: int
    pending: int
    escalated: int
    avg_resolution_minutes: float

class TaskCreate(BaseModel):
    ticket_id: str
    title: str
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Optional[str] = "Medium"
    work_type: Optional[str] = "Task"

class TaskUpdate(BaseModel):
    status: Optional[str] = None
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Optional[str] = None
    title: Optional[str] = None

class TaskResponse(BaseModel):
    id: str
    ticket_id: str
    title: str
    description: Optional[str] = None
    status: str
    assigned_to: Optional[str] = None
    assigned_agent_name: Optional[str] = None
    priority: str
    work_type: str
    created_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class WorkUpdateCreate(BaseModel):
    ticket_id: str
    content: str
    update_type: Optional[str] = "progress"
    is_visible_to_user: Optional[bool] = True

class WorkUpdateResponse(BaseModel):
    id: str
    ticket_id: str
    agent_name: str
    update_type: str
    content: str
    is_visible_to_user: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
