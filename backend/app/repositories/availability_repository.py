"""AlumniConnect Mentor Availability Repository"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.entities import Booking, MentorAvailability


class AvailabilityRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, availability_id: int, lock: bool = False) -> Optional[MentorAvailability]:
        query = self.db.query(MentorAvailability).filter(
            MentorAvailability.availability_id == availability_id
        )
        if lock:
            # Only this table's row: the joined rows have their own place in the lock order.
            query = query.with_for_update(of=MentorAvailability).populate_existing()
        return query.first()

    def find_overlapping_slot(
        self,
        mentor_user_id: int,
        starts_at: datetime,
        ends_at: datetime,
        exclude_id: Optional[int] = None,
    ) -> Optional[MentorAvailability]:
        """Finds any slot owned by the mentor that overlaps with the proposed [starts_at, ends_at) interval."""
        query = self.db.query(MentorAvailability).filter(
            MentorAvailability.mentor_user_id == mentor_user_id,
            MentorAvailability.slot_status.in_(["OPEN", "BOOKED"]),
            MentorAvailability.starts_at < ends_at,
            MentorAvailability.ends_at > starts_at,
        )
        if exclude_id:
            query = query.filter(MentorAvailability.availability_id != exclude_id)
        return query.first()

    def create_slot(
        self, mentor_user_id: int, starts_at: datetime, ends_at: datetime
    ) -> MentorAvailability:
        slot = MentorAvailability(
            mentor_user_id=mentor_user_id,
            starts_at=starts_at,
            ends_at=ends_at,
            slot_status="OPEN",
            created_at=datetime.utcnow(),
        )
        self.db.add(slot)
        self.db.flush()
        return slot

    def list_mentor_slots(
        self, mentor_user_id: int, include_past: bool = False
    ) -> List[MentorAvailability]:
        query = self.db.query(MentorAvailability).filter(
            MentorAvailability.mentor_user_id == mentor_user_id
        )
        if not include_past:
            query = query.filter(MentorAvailability.ends_at >= datetime.utcnow())
        return query.order_by(MentorAvailability.starts_at.asc()).all()

    def list_open_slots_for_mentor(self, mentor_user_id: int) -> List[MentorAvailability]:
        return (
            self.db.query(MentorAvailability)
            .filter(
                MentorAvailability.mentor_user_id == mentor_user_id,
                MentorAvailability.slot_status == "OPEN",
                MentorAvailability.starts_at > datetime.utcnow(),
            )
            .order_by(MentorAvailability.starts_at.asc())
            .all()
        )

    def has_bookings(self, availability_id: int) -> bool:
        return (
            self.db.query(Booking.booking_id)
            .filter(Booking.availability_id == availability_id)
            .first()
            is not None
        )
