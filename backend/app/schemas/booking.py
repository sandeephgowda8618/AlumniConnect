"""AlumniConnect Pydantic Schemas for Bookings"""

from app.core.clock import UtcDatetime
from typing import Literal, Optional
from pydantic import ConfigDict, BaseModel, Field


class BookingCreate(BaseModel):
    availability_id: int
    allocation_id: int
    booking_type: Literal["MENTORSHIP", "MOCK_INTERVIEW"] = "MENTORSHIP"
    idempotency_key: str = Field(min_length=1, max_length=100)


class BookingCancelRequest(BaseModel):
    reason: Optional[str] = Field("Cancelled by user", max_length=1000)


class BookingOut(BaseModel):
    booking_id: int
    allocation_id: int
    availability_id: int
    booking_type: str
    booking_status: str
    booked_at: UtcDatetime
    cancelled_at: Optional[UtcDatetime] = None
    cancellation_reason: Optional[str] = None
    idempotency_key: str

    # Joined contextual attributes
    student_user_id: Optional[int] = None
    student_name: Optional[str] = None
    mentor_user_id: Optional[int] = None
    mentor_name: Optional[str] = None
    slot_starts_at: Optional[UtcDatetime] = None
    slot_ends_at: Optional[UtcDatetime] = None
    session_id: Optional[int] = None
    session_status: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
