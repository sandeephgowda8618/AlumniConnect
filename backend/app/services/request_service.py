"""AlumniConnect Mentorship Request Service
Implements SP01 atomic acceptance transaction, lifecycle state transitions,
and transactional outbox event creation.
"""

from typing import List, Optional, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from app.repositories.request_repository import RequestRepository
from app.repositories.allocation_repository import AllocationRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.audit_repository import AuditRepository
from app.core.database import workflow
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.services.projection_service import project_now
from app.services.cache_service import CacheService
from app.models.entities import (
    MentorAllocation,
    MentorProfile,
    MentorshipRequest,
    StudentProfile,
)


class RequestService:
    def __init__(self, db: Session):
        self.db = db
        self.req_repo = RequestRepository(db)
        self.alloc_repo = AllocationRepository(db)
        self.profile_repo = ProfileRepository(db)
        self.notif_repo = NotificationRepository(db)
        self.audit_repo = AuditRepository(db)

    def _find_replay(
        self, idempotency_key: Optional[str], payload: Tuple[int, int, int, str]
    ) -> Optional[MentorshipRequest]:
        existing = idempotency_key and self.req_repo.get_by_idempotency_key(idempotency_key)
        if not existing:
            return None
        original = (
            existing.student_user_id,
            existing.mentor_user_id,
            existing.domain_id,
            existing.request_message,
        )
        if original != payload:
            raise ConflictError("Idempotency key was already used for another request")
        return existing

    @workflow
    def submit_request(
        self,
        student_user_id: int,
        mentor_user_id: int,
        domain_id: int,
        request_message: str,
        career_goal: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> MentorshipRequest:
        # A retry of a submission that already succeeded returns the original request.
        payload = (student_user_id, mentor_user_id, domain_id, request_message)
        replay = self._find_replay(idempotency_key, payload)
        if replay:
            return replay

        student, mentor = self.profile_repo.lock_participants(student_user_id, mentor_user_id)
        if not student or student.user.account_status != "ACTIVE":
            raise ForbiddenError("Student account is not active")
        if not mentor or mentor.user.account_status != "ACTIVE":
            raise NotFoundError("Target mentor is not active")
        if not mentor.accepting_requests:
            raise ConflictError("Mentor is not currently accepting new requests")

        # The same submission may have been completed while this one waited for the locks.
        replay = self._find_replay(idempotency_key, payload)
        if replay:
            return replay

        # Check duplicate pending request (BR-T02)
        existing = self.req_repo.find_pending_request(student_user_id, mentor_user_id, domain_id)
        if existing:
            raise ConflictError(
                "You already have a pending request with this mentor in this domain"
            )

        # Insert request
        req = self.req_repo.create_request(
            student_user_id=student_user_id,
            mentor_user_id=mentor_user_id,
            domain_id=domain_id,
            request_message=request_message,
            career_goal_snapshot=career_goal or student.career_goal,
            idempotency_key=idempotency_key,
        )

        # Transactional outbox event
        dedupe = f"outbox:req_created:{req.request_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="MENTORSHIP_REQUEST",
            aggregate_id=req.request_id,
            event_type="MENTORSHIP_REQUEST_SUBMITTED",
            payload={
                "request_id": req.request_id,
                "student_user_id": student_user_id,
                "mentor_user_id": mentor_user_id,
                "domain_id": domain_id,
                "student_name": student.user.display_name,
            },
            dedupe_key=dedupe,
        )

        self.db.commit()
        return req

    def _lock_pending_request(
        self, request_id: int, actor_user_id: int, action: str
    ) -> Tuple[MentorshipRequest, StudentProfile, MentorProfile]:
        """Lock student, mentor, then request, and check that this mentor may decide it."""
        found = self.req_repo.get_by_id(request_id)  # only to learn which people to lock
        if not found:
            raise NotFoundError("Mentorship request not found")
        if found.mentor_user_id != actor_user_id:
            raise ForbiddenError(f"Only the addressed mentor may {action} this request")
        student, mentor = self.profile_repo.lock_participants(
            found.student_user_id, found.mentor_user_id
        )
        req = self.req_repo.get_by_id(request_id, lock=True)
        if req.request_status != "PENDING":
            raise ConflictError(f"Request is already in {req.request_status} status")
        if student.user.account_status != "ACTIVE" or mentor.user.account_status != "ACTIVE":
            raise ConflictError("Student or mentor account is not active")
        return req, student, mentor

    @workflow
    def accept_request(self, request_id: int, actor_user_id: int) -> MentorAllocation:
        """Executes the SP01 atomic acceptance transaction."""
        req, _student, mentor = self._lock_pending_request(request_id, actor_user_id, "accept")
        if not mentor.accepting_requests:
            raise ConflictError("Turn on 'accepting requests' before accepting a mentee")

        active_count = self.profile_repo.get_mentor_active_mentees_count(actor_user_id)
        if active_count >= mentor.max_active_mentees:
            raise ConflictError("You have reached your maximum active mentee capacity")

        if self.alloc_repo.find_active_allocation(req.student_user_id, req.mentor_user_id):
            raise ConflictError("An active allocation already exists for this student and mentor")

        # Create Allocation
        alloc = self.alloc_repo.create_allocation(request_id=request_id)

        # Update Request Status to ACCEPTED
        req.request_status = "ACCEPTED"
        req.decision_at = datetime.utcnow()
        req.decided_by_user_id = actor_user_id
        req.decision_reason = "Accepted by mentor"

        # Audit log
        self.audit_repo.log_event(
            entity_type="MENTORSHIP_REQUEST",
            entity_id=request_id,
            action="ACCEPTED",
            actor_user_id=actor_user_id,
            old_values={"request_status": "PENDING"},
            new_values={"request_status": "ACCEPTED", "allocation_id": alloc.allocation_id},
        )

        # Transactional outbox event
        dedupe = f"outbox:req_accepted:{request_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="MENTORSHIP_REQUEST",
            aggregate_id=request_id,
            event_type="MENTORSHIP_REQUEST_ACCEPTED",
            payload={
                "request_id": request_id,
                "allocation_id": alloc.allocation_id,
                "student_user_id": req.student_user_id,
                "mentor_user_id": req.mentor_user_id,
                "actor_user_id": actor_user_id,
            },
            dedupe_key=dedupe,
        )

        self.db.commit()

        CacheService.invalidate_mentor_profile(req.mentor_user_id)
        CacheService.invalidate_all_recommendations()
        project_now(self.db, req.student_user_id)

        return alloc

    @workflow
    def reject_request(
        self, request_id: int, actor_user_id: int, reason: Optional[str] = None
    ) -> MentorshipRequest:
        req, _student, _mentor = self._lock_pending_request(request_id, actor_user_id, "reject")

        req.request_status = "REJECTED"
        req.decision_at = datetime.utcnow()
        req.decided_by_user_id = actor_user_id
        req.decision_reason = reason or "Declined by mentor"

        self.audit_repo.log_event(
            entity_type="MENTORSHIP_REQUEST",
            entity_id=request_id,
            action="REJECTED",
            actor_user_id=actor_user_id,
            old_values={"request_status": "PENDING"},
            new_values={"request_status": "REJECTED", "reason": reason},
        )

        dedupe = f"outbox:req_rejected:{request_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="MENTORSHIP_REQUEST",
            aggregate_id=request_id,
            event_type="MENTORSHIP_REQUEST_REJECTED",
            payload={
                "request_id": request_id,
                "student_user_id": req.student_user_id,
                "mentor_user_id": req.mentor_user_id,
                "reason": reason,
            },
            dedupe_key=dedupe,
        )

        self.db.commit()
        return req

    @workflow
    def cancel_request(self, request_id: int, actor_user_id: int) -> MentorshipRequest:
        found = self.req_repo.get_by_id(request_id)
        if not found:
            raise NotFoundError("Mentorship request not found")
        if found.student_user_id != actor_user_id:
            raise ForbiddenError("Only the student who submitted this request may cancel it")
        self.profile_repo.lock_participants(found.student_user_id, found.mentor_user_id)
        req = self.req_repo.get_by_id(request_id, lock=True)
        if req.request_status != "PENDING":
            raise ConflictError("Only PENDING requests can be cancelled")

        req.request_status = "CANCELLED"
        req.decision_at = datetime.utcnow()
        req.decided_by_user_id = actor_user_id
        req.decision_reason = "Cancelled by student"

        self.audit_repo.log_event(
            entity_type="MENTORSHIP_REQUEST",
            entity_id=request_id,
            action="CANCELLED",
            actor_user_id=actor_user_id,
            old_values={"request_status": "PENDING"},
            new_values={"request_status": "CANCELLED"},
        )

        dedupe = f"outbox:req_cancelled:{request_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="MENTORSHIP_REQUEST",
            aggregate_id=request_id,
            event_type="MENTORSHIP_REQUEST_CANCELLED",
            payload={
                "request_id": request_id,
                "student_user_id": req.student_user_id,
                "mentor_user_id": req.mentor_user_id,
                "student_name": req.student.user.display_name
                if req.student and req.student.user
                else "A student",
            },
            dedupe_key=dedupe,
        )

        self.db.commit()
        return req

    def list_student_requests(self, student_user_id: int) -> List[MentorshipRequest]:
        return self.req_repo.list_student_requests(student_user_id)

    def list_mentor_inbox(self, mentor_user_id: int) -> List[MentorshipRequest]:
        return self.req_repo.list_mentor_pending_inbox(mentor_user_id)

    def list_mentor_history(self, mentor_user_id: int) -> List[MentorshipRequest]:
        return self.req_repo.list_mentor_request_history(mentor_user_id)
