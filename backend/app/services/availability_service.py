"""AlumniConnect Mentor Availability Service"""

from typing import List
from datetime import datetime
from sqlalchemy.orm import Session
from app.core.clock import to_naive_utc
from app.core.database import workflow
from app.core.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.repositories.audit_repository import AuditRepository
from app.repositories.availability_repository import AvailabilityRepository
from app.repositories.profile_repository import ProfileRepository
from app.models.entities import MentorAvailability


class AvailabilityService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = AvailabilityRepository(db)
        self.profile_repo = ProfileRepository(db)

    @workflow
    def create_slot(
        self, mentor_user_id: int, starts_at: datetime, ends_at: datetime
    ) -> MentorAvailability:
        starts_at = to_naive_utc(starts_at)
        ends_at = to_naive_utc(ends_at)

        if ends_at <= starts_at:
            raise DomainError("Slot end time must be strictly after start time")

        if starts_at <= datetime.utcnow():
            raise DomainError("Availability slots must be scheduled in the future")

        # Serialize the check-and-insert operation per mentor. Exact-slot UNIQUE
        # constraints do not protect partially overlapping intervals.
        if not self.profile_repo.lock_mentor_profile(mentor_user_id):
            raise NotFoundError("Mentor profile not found")

        # Overlap check
        overlap = self.repo.find_overlapping_slot(mentor_user_id, starts_at, ends_at)
        if overlap:
            raise ConflictError(
                f"Slot overlaps with an existing slot from {overlap.starts_at} to {overlap.ends_at}"
            )

        slot = self.repo.create_slot(mentor_user_id, starts_at, ends_at)
        self.db.commit()
        return slot

    def list_mentor_slots(
        self, mentor_user_id: int, include_past: bool = False
    ) -> List[MentorAvailability]:
        return self.repo.list_mentor_slots(mentor_user_id, include_past=include_past)

    def list_open_slots_for_mentor(self, mentor_user_id: int) -> List[MentorAvailability]:
        return self.repo.list_open_slots_for_mentor(mentor_user_id)

    @workflow
    def withdraw_slot(self, availability_id: int, mentor_user_id: int) -> bool:
        # Waits for a booking in progress, which holds the same mentor lock.
        self.profile_repo.lock_mentor_profile(mentor_user_id)
        slot = self.repo.get_by_id(availability_id, lock=True)
        if not slot:
            raise NotFoundError("Availability slot not found")
        if slot.mentor_user_id != mentor_user_id:
            raise ForbiddenError("Not authorized to withdraw this slot")
        if slot.slot_status != "OPEN":
            raise ConflictError("Only OPEN slots can be withdrawn")

        # A slot with a cancelled booking is part of that booking's history, so it is closed
        # to new bookings but kept.
        if self.repo.has_bookings(availability_id):
            slot.slot_status = "BLOCKED"
        else:
            self.db.delete(slot)
        AuditRepository(self.db).log_event(
            entity_type="MENTOR_AVAILABILITY",
            entity_id=availability_id,
            action="WITHDRAWN",
            actor_user_id=mentor_user_id,
            old_values={"slot_status": "OPEN", "starts_at": slot.starts_at.isoformat()},
        )
        self.db.commit()
        return True
