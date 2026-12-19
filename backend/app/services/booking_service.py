"""AlumniConnect Booking Service
Implements SP02 Atomic Booking Creation (concurrency row-locks, overlap guards, idempotency)
and SP03 Booking Cancellation.
"""

from typing import List, Optional, Tuple
from uuid import uuid4
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.repositories.booking_repository import BookingRepository
from app.repositories.availability_repository import AvailabilityRepository
from app.repositories.allocation_repository import AllocationRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.audit_repository import AuditRepository
from app.core.config import settings
from app.core.database import workflow
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.models.entities import Booking, UserAccount


class BookingService:
    def __init__(self, db: Session):
        self.db = db
        self.booking_repo = BookingRepository(db)
        self.avail_repo = AvailabilityRepository(db)
        self.alloc_repo = AllocationRepository(db)
        self.profile_repo = ProfileRepository(db)
        self.session_repo = SessionRepository(db)
        self.notif_repo = NotificationRepository(db)
        self.audit_repo = AuditRepository(db)

    def _find_replay(
        self, idempotency_key: str, payload: Tuple[int, int, int, str]
    ) -> Optional[Booking]:
        existing = self.booking_repo.get_by_idempotency_key(idempotency_key)
        if existing is None:
            return None
        original = (
            existing.allocation.request.student_user_id,
            existing.availability_id,
            existing.allocation_id,
            existing.booking_type,
        )
        if original != payload:
            raise ConflictError("Idempotency key was already used for a different booking")
        return existing

    @workflow
    def create_booking(
        self,
        actor_user_id: int,
        availability_id: int,
        allocation_id: int,
        booking_type: str = "MENTORSHIP",
        idempotency_key: Optional[str] = None,
    ) -> Booking:
        """Executes the SP02 Atomic Booking Transaction with row locks and overlap checks."""
        idempotency_key = idempotency_key or f"auto:{uuid4().hex}"

        # 1. A retry of a booking that already succeeded returns the original (BR-T14), but
        # only to the student who made it.
        payload = (actor_user_id, availability_id, allocation_id, booking_type)
        replay = self._find_replay(idempotency_key, payload)
        if replay:
            return replay

        # 2. Learn who to lock, then lock student, mentor, allocation and slot in that order.
        found = self.alloc_repo.get_by_id(allocation_id)
        if not found:
            raise NotFoundError("Active allocation is required for booking")
        mentor_user_id = found.request.mentor_user_id
        if found.request.student_user_id != actor_user_id:
            raise ForbiddenError("Allocation does not match student and mentor participants")

        student, mentor = self.profile_repo.lock_participants(actor_user_id, mentor_user_id)
        if not student or student.user.account_status != "ACTIVE":
            raise ForbiddenError("Caller is not an active student mentee")
        if not mentor or mentor.user.account_status != "ACTIVE":
            raise ConflictError("Mentor account is not active")

        # The same request may have been completed while this one waited for the locks.
        replay = self._find_replay(idempotency_key, payload)
        if replay:
            return replay

        alloc = self.alloc_repo.get_by_id(allocation_id, lock=True)
        if alloc.allocation_status != "ACTIVE":
            raise ConflictError("Active allocation is required for booking")

        slot = self.avail_repo.get_by_id(availability_id, lock=True)
        if not slot:
            raise NotFoundError("Availability slot not found")
        if slot.mentor_user_id != mentor_user_id:
            raise ForbiddenError("Allocation does not match student and mentor participants")
        if slot.slot_status != "OPEN":
            raise ConflictError(f"Availability slot is already {slot.slot_status}")
        if slot.starts_at <= datetime.utcnow():
            raise ConflictError("Cannot reserve a slot in the past")

        # 3. Both people are locked, so these answers cannot change before the commit.
        if self.booking_repo.check_student_conflict(actor_user_id, slot.starts_at, slot.ends_at):
            raise ConflictError(
                "Student has an overlapping confirmed booking during this time slot"
            )
        if self.booking_repo.check_mentor_conflict(mentor_user_id, slot.starts_at, slot.ends_at):
            raise ConflictError("Mentor has an overlapping confirmed booking during this time slot")

        # 4. Insert Booking
        booking = self.booking_repo.create_booking(
            allocation_id=allocation_id,
            availability_id=availability_id,
            booking_type=booking_type,
            idempotency_key=idempotency_key,
        )

        # 5. Update Slot Status to BOOKED
        slot.slot_status = "BOOKED"

        # 6. Insert Planned Mentorship Session (SCHEDULED)
        session = self.session_repo.create_session(booking.booking_id)

        # 7. Transactional Outbox Event
        dedupe = f"outbox:booking_created:{booking.booking_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="BOOKING",
            aggregate_id=booking.booking_id,
            event_type="BOOKING_CONFIRMED",
            payload={
                "booking_id": booking.booking_id,
                "session_id": session.session_id,
                "student_user_id": actor_user_id,
                "mentor_user_id": slot.mentor_user_id,
                "starts_at": slot.starts_at.isoformat(),
                "ends_at": slot.ends_at.isoformat(),
            },
            dedupe_key=dedupe,
        )
        self.audit_repo.log_event(
            entity_type="BOOKING",
            entity_id=booking.booking_id,
            action="CONFIRMED",
            actor_user_id=actor_user_id,
            new_values={"availability_id": availability_id, "allocation_id": allocation_id},
        )

        self.db.commit()
        return booking

    @workflow
    def cancel_booking(self, booking_id: int, actor_user_id: int, reason: Optional[str]) -> Booking:
        """Executes the SP03 Booking Cancellation Transaction."""
        found = self.booking_repo.get_by_id(booking_id)
        if not found:
            raise NotFoundError("Booking not found")
        req = found.allocation.request
        availability_id = found.availability_id
        if actor_user_id not in (req.student_user_id, req.mentor_user_id):
            user = self.db.query(UserAccount).filter(UserAccount.user_id == actor_user_id).first()
            if not user or not user.role or user.role.role_code != "ADMINISTRATOR":
                raise ForbiddenError("Not authorized to cancel this booking")

        # Same lock order as create_booking: people, slot, booking.
        self.profile_repo.lock_participants(req.student_user_id, req.mentor_user_id)
        slot = self.avail_repo.get_by_id(availability_id, lock=True)
        booking = self.booking_repo.get_by_id(booking_id, lock=True)
        if booking.booking_status != "CONFIRMED":
            raise ConflictError(f"Booking is already in {booking.booking_status} status")
        if booking.session and booking.session.session_status != "SCHEDULED":
            raise ConflictError("The outcome of this session has already been recorded")

        # Check Cancellation Cutoff (Business Rules BR-T16, BR-T17)
        cutoff_hours = settings.BOOKING_CANCELLATION_CUTOFF_HOURS
        time_to_slot = slot.starts_at - datetime.utcnow()
        if time_to_slot < timedelta(hours=cutoff_hours):
            raise ConflictError(
                f"Cancellation window closed. Bookings must be cancelled at least {cutoff_hours} hours prior to start time."
            )

        # Update booking
        booking.booking_status = "CANCELLED"
        booking.cancelled_at = datetime.utcnow()
        booking.cancelled_by_user_id = actor_user_id
        booking.cancellation_reason = reason

        # Update scheduled session
        if booking.session:
            booking.session.session_status = "CANCELLED"

        # Reopen slot if in future and policy allows
        if settings.REOPEN_SLOT_ON_CANCELLATION and slot.starts_at > datetime.utcnow():
            slot.slot_status = "OPEN"

        self.audit_repo.log_event(
            entity_type="BOOKING",
            entity_id=booking_id,
            action="CANCELLED",
            actor_user_id=actor_user_id,
            old_values={"booking_status": "CONFIRMED"},
            new_values={"booking_status": "CANCELLED", "reason": reason},
        )

        # Outbox event
        dedupe = f"outbox:booking_cancelled:{booking_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="BOOKING",
            aggregate_id=booking_id,
            event_type="BOOKING_CANCELLED",
            payload={
                "booking_id": booking_id,
                "cancelled_by_user_id": actor_user_id,
                "student_user_id": req.student_user_id,
                "mentor_user_id": req.mentor_user_id,
                "reason": reason,
            },
            dedupe_key=dedupe,
        )

        self.db.commit()
        return booking

    def list_student_bookings(self, student_user_id: int) -> List[Booking]:
        return self.booking_repo.list_student_bookings(student_user_id)

    def list_mentor_bookings(self, mentor_user_id: int) -> List[Booking]:
        return self.booking_repo.list_mentor_bookings(mentor_user_id)
