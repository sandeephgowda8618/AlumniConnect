"""AlumniConnect Pydantic Schemas for Mentorship Requests and Allocations"""

from typing import Annotated, Literal, Optional

from app.core.clock import UtcDatetime
from pydantic import ConfigDict, BaseModel, Field, StringConstraints


class MentorshipRequestCreate(BaseModel):
    mentor_user_id: int
    domain_id: int
    request_message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
    ]
    career_goal_snapshot: Optional[str] = Field(None, max_length=2000)
    idempotency_key: Optional[str] = Field(None, min_length=1, max_length=100)


class MentorshipRequestDecision(BaseModel):
    decision: Literal["ACCEPT", "REJECT"]
    decision_reason: Optional[str] = Field(None, max_length=120)
    response_note: Optional[str] = None


class MentorshipRequestOut(BaseModel):
    request_id: int
    student_user_id: int
    student_name: Optional[str] = None
    student_programme: Optional[str] = None
    mentor_user_id: int
    mentor_name: Optional[str] = None
    mentor_job_title: Optional[str] = None
    domain_id: int
    domain_name: Optional[str] = None
    request_message: str
    career_goal_snapshot: Optional[str] = None
    request_status: str
    submitted_at: UtcDatetime
    decision_at: Optional[UtcDatetime] = None
    decision_reason: Optional[str] = None
    response_note: Optional[str] = None
    allocation_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class MentorAllocationOut(BaseModel):
    allocation_id: int
    request_id: int
    student_user_id: int
    student_name: str
    mentor_user_id: int
    mentor_name: str
    domain_name: str
    allocation_status: str
    allocated_at: UtcDatetime
    ended_at: Optional[UtcDatetime] = None
    termination_reason: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
