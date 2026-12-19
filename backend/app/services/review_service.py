"""AlumniConnect Feedback & Mentor Review Service
Implements SP05 Student Mentor Review and Two-Way Session Feedback.
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from app.core.database import workflow
from app.core.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.repositories.review_repository import ReviewRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.notification_repository import NotificationRepository
from app.services.cache_service import CacheService
from app.models.entities import SessionFeedback, MentorReview


class ReviewService:
    def __init__(self, db: Session):
        self.db = db
        self.review_repo = ReviewRepository(db)
        self.session_repo = SessionRepository(db)
        self.notif_repo = NotificationRepository(db)

    @workflow
    def submit_session_feedback(
        self,
        session_id: int,
        actor_user_id: int,
        comm_rating: Optional[int] = None,
        help_rating: Optional[int] = None,
        prep_rating: Optional[int] = None,
        comments: Optional[str] = None,
    ) -> SessionFeedback:
        sess = self.session_repo.get_by_id(session_id)
        if not sess:
            raise NotFoundError("Mentorship session not found")

        req = sess.booking.allocation.request
        if actor_user_id != req.student_user_id and actor_user_id != req.mentor_user_id:
            raise ForbiddenError("Only participants in this session may submit feedback")

        if sess.session_status != "COMPLETED":
            raise ConflictError("Feedback can only be submitted for COMPLETED sessions")

        existing = self.review_repo.get_feedback(session_id, actor_user_id)
        if existing:
            raise ConflictError("You have already submitted feedback for this session")

        fb = self.review_repo.create_feedback(
            session_id=session_id,
            user_id=actor_user_id,
            comm_rating=comm_rating,
            help_rating=help_rating,
            prep_rating=prep_rating,
            comments=comments,
        )
        recipient_user_id = (
            req.mentor_user_id if actor_user_id == req.student_user_id else req.student_user_id
        )
        self.notif_repo.create_outbox_event(
            aggregate_type="SESSION_FEEDBACK",
            aggregate_id=fb.feedback_id,
            event_type="SESSION_FEEDBACK_SUBMITTED",
            payload={
                "feedback_id": fb.feedback_id,
                "session_id": session_id,
                "sender_user_id": actor_user_id,
                "recipient_user_id": recipient_user_id,
            },
            dedupe_key=f"outbox:session_feedback:{fb.feedback_id}",
        )
        self.db.commit()
        return fb

    @workflow
    def submit_mentor_review(
        self, session_id: int, actor_user_id: int, rating: int, review_text: Optional[str] = None
    ) -> MentorReview:
        """Executes SP05 Student Mentor Review submission."""
        sess = self.session_repo.get_by_id(session_id, lock=True)
        if not sess:
            raise NotFoundError("Mentorship session not found")

        req = sess.booking.allocation.request
        if actor_user_id != req.student_user_id:
            raise ForbiddenError(
                "Only the participating student may review the mentor for this session"
            )

        if sess.session_status != "COMPLETED":
            raise ConflictError("Reviews can only be submitted for COMPLETED sessions")

        if rating < 1 or rating > 5:
            raise DomainError("Rating must be an integer between 1 and 5")

        existing = self.review_repo.get_review_by_session(session_id)
        if existing:
            raise ConflictError("A review has already been submitted for this session")

        rev = self.review_repo.create_mentor_review(
            session_id=session_id, rating=rating, review_text=review_text
        )

        mentor_user_id = req.mentor_user_id

        # Transactional outbox event
        dedupe = f"outbox:review_submitted:{rev.review_id}"
        self.notif_repo.create_outbox_event(
            aggregate_type="MENTOR_REVIEW",
            aggregate_id=rev.review_id,
            event_type="MENTOR_REVIEW_SUBMITTED",
            payload={
                "review_id": rev.review_id,
                "session_id": session_id,
                "student_user_id": actor_user_id,
                "mentor_user_id": req.mentor_user_id,
                "rating": rating,
            },
            dedupe_key=dedupe,
        )

        self.db.commit()
        # After the commit, or a concurrent reader could cache the old rating again.
        CacheService.invalidate_mentor_profile(mentor_user_id)
        CacheService.invalidate_all_recommendations()  # the rating is part of the score
        return rev

    def list_mentor_reviews(self, mentor_user_id: int) -> List[MentorReview]:
        return self.review_repo.list_mentor_reviews(mentor_user_id)
