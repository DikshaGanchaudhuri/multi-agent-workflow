from pydantic import BaseModel
from typing import Optional
from enum import Enum

class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

class WorkflowRequest(BaseModel):
    task: str
    context: Optional[str] = None

class WorkflowResponse(BaseModel):
    workflow_id: str
    status: WorkflowStatus
    task: str
    plan: Optional[list[str]] = None
    result: Optional[str] = None
    review: Optional[str] = None
    approved: Optional[bool] = None
    retry_count: Optional[int] = 0
    error: Optional[str] = None