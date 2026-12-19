"""AlumniConnect Mentorship Session Service
Implements SP04 Session Outcome Recording and Skill Assessments.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from app.core.clock import to_naive_utc
from app.core.database import workflow
from app.core.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.repositories.audit_repository import AuditRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.notification_repository import NotificationRepository
from app.models.entities import MentorshipSession


class SessionService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = SessionRepository(db)
        self.notif_repo = NotificationRepository(db)
        self.audit_repo = AuditRepository(db)
        self.profile_repo = ProfileRepository(db)

    @workflow
    def record_outcome(
        self,
        session_id: int,
        actor_user_id: int,
        new_status: str,
        actual_start: Optional[datetime] = None,
        actual_end: Optional[datetime] = None,
        discussion: Optional[str] = None,
        observations: Optional[str] = None,
        improvement_areas: Optional[str] = None,
        next_steps: Optional[str] = None,
        preparation_rec: Optional[str] = None,
        skill_assessments: Optional[List[Dict[str, Any]]] = None,
    ) -> MentorshipSession:
        """Executes SP04 logic: updates session record and skill assessments atomically."""
        if new_status not in ("COMPLETED", "CANCELLED", "NO_SHOW"):
            raise DomainError("Status must be COMPLETED, CANCELLED, or NO_SHOW")

        found = self.repo.get_by_id(session_id)
        if not found:
            raise NotFoundError("Mentorship session not found")
        req = found.booking.allocation.request
        if req.mentor_user_id != actor_user_id:
            raise ForbiddenError("Only the assigned mentor may record this session outcome")
        # The same first locks as cancel_booking, so only one of the two can happen.
        self.profile_repo.lock_participants(req.student_user_id, req.mentor_user_id)
        sess = self.repo.get_by_id(session_id, lock=True)
        if sess.session_status != "SCHEDULED":
            raise ConflictError(
                f"Outcome can only be recorded for SCHEDULED sessions, currently {sess.session_status}"
            )

        actual_start, actual_end = to_naive_utc(actual_start), to_naive_utc(actual_end)
        if new_status == "COMPLETED":
            # The specification requires both times. Unless told otherwise the session ran as booked.
            actual_start = actual_start or sess.booking.availability.starts_at
            actual_end = actual_end or sess.booking.availability.ends_at
        if actual_start and actual_end and actual_end < actual_start:
            raise DomainError("Session end cannot be before its start")

        updated_sess = self.repo.record_outcome(
            session_id=session_id,
            new_status=new_status,
            recorded_by_user_id=actor_user_id,
            actual_start=actual_start,
            actual_end=actual_end,
            discussion=discussion,
            observations=observations,
            improvement_areas=improvement_areas,
            next_steps=next_steps,
            preparation_rec=preparation_rec,
        )

        # Record skill assessments if provided
        if skill_assessments and new_status == "COMPLETED":
            for sa in skill_assessments:
                self.repo.add_skill_assessment(
                    session_id=session_id,
                    skill_id=sa["skill_id"],
                    result=sa["assessment_result"],
                    notes=sa.get("assessment_notes"),
                )

        self.audit_repo.log_event(
            entity_type="MENTORSHIP_SESSION",
            entity_id=session_id,
            action="SESSION_OUTCOME_RECORDED",
            actor_user_id=actor_user_id,
            old_values={"session_status": "SCHEDULED"},
            new_values={"session_status": new_status},
        )

        # Outbox event
        dedupe = f"outbox:session_outcome:{session_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="MENTORSHIP_SESSION",
            aggregate_id=session_id,
            event_type="SESSION_OUTCOME_RECORDED",
            payload={
                "session_id": session_id,
                "booking_id": sess.booking_id,
                "status": new_status,
                "student_user_id": req.student_user_id,
                "mentor_user_id": req.mentor_user_id,
            },
            dedupe_key=dedupe,
        )

        self.db.commit()
        return updated_sess

    def get_session(self, session_id: int) -> Optional[MentorshipSession]:
        return self.repo.get_by_id(session_id)

    def list_student_sessions(self, student_user_id: int) -> List[MentorshipSession]:
        return self.repo.list_student_sessions(student_user_id)

    def list_mentor_sessions(self, mentor_user_id: int) -> List[MentorshipSession]:
        return self.repo.list_mentor_sessions(mentor_user_id)
