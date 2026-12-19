"""AlumniConnect Notification & Transactional Outbox Repository"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.entities import NotificationOutbox, Notification


class NotificationRepository:
    def __init__(self, db: Session):
        self.db = db

    # --- Outbox Operations ---

    def create_outbox_event(
        self,
        aggregate_type: str,
        aggregate_id: int,
        event_type: str,
        payload: Dict[str, Any],
        dedupe_key: str,
    ) -> NotificationOutbox:
        # Avoid duplicate outbox entries with same dedupe_key
        existing = (
            self.db.query(NotificationOutbox)
            .filter(NotificationOutbox.dedupe_key == dedupe_key)
            .first()
        )
        if existing:
            return existing

        event = NotificationOutbox(
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            event_type=event_type,
            payload_json=payload,
            delivery_status="PENDING",
            dedupe_key=dedupe_key,
            created_at=datetime.utcnow(),
        )
        self.db.add(event)
        self.db.flush()
        return event

    def claim_outbox_events(self, limit: int, lease_seconds: int) -> List[int]:
        """Reserve due events for this worker. The caller commits straight away."""
        now = datetime.utcnow()
        due = or_(
            NotificationOutbox.next_attempt_at.is_(None), NotificationOutbox.next_attempt_at <= now
        )
        events = (
            self.db.query(NotificationOutbox)
            # PROCESSING is included: once its lease has run out, the worker that held it died.
            .filter(NotificationOutbox.delivery_status.in_(("PENDING", "PROCESSING")), due)
            .order_by(NotificationOutbox.created_at, NotificationOutbox.outbox_id)
            .limit(limit)
            .with_for_update(skip_locked=True)
            .all()
        )
        for event in events:
            event.delivery_status = "PROCESSING"
            event.next_attempt_at = now + timedelta(seconds=lease_seconds)
        self.db.flush()
        return [event.outbox_id for event in events]

    def lock_claimed_event(self, outbox_id: int) -> Optional[NotificationOutbox]:
        return (
            self.db.query(NotificationOutbox)
            .filter(
                NotificationOutbox.outbox_id == outbox_id,
                NotificationOutbox.delivery_status == "PROCESSING",
            )
            .with_for_update(skip_locked=True)
            .first()
        )

    def mark_outbox_delivered(self, outbox_id: int) -> None:
        event = self.db.get_one(NotificationOutbox, outbox_id)
        event.delivery_status = "SENT"
        event.processed_at = datetime.utcnow()
        event.next_attempt_at = None
        event.last_error = None
        self.db.flush()

    def mark_outbox_failed(self, outbox_id: int, error_msg: str) -> str:
        """Schedule another attempt with exponential backoff, or give up after the maximum."""
        event = self.db.get_one(NotificationOutbox, outbox_id)
        event.attempt_count += 1
        event.last_error = error_msg[:2000]
        if event.attempt_count >= settings.OUTBOX_MAX_RETRIES:
            event.delivery_status = "FAILED"
            event.next_attempt_at = None
        else:
            event.delivery_status = "PENDING"
            delay = settings.OUTBOX_RETRY_BASE_SECONDS * 2 ** (event.attempt_count - 1)
            event.next_attempt_at = datetime.utcnow() + timedelta(seconds=delay)
        self.db.flush()
        return event.delivery_status

    def postpone_outbox_event(self, outbox_id: int, reason: str) -> None:
        event = self.db.get_one(NotificationOutbox, outbox_id)
        event.delivery_status = "PENDING"
        event.last_error = reason
        event.next_attempt_at = datetime.utcnow() + timedelta(
            seconds=settings.OUTBOX_RETRY_BASE_SECONDS
        )
        self.db.flush()

    def retry_failed_events(self) -> int:
        count = (
            self.db.query(NotificationOutbox)
            .filter(NotificationOutbox.delivery_status == "FAILED")
            .update({"delivery_status": "PENDING", "attempt_count": 0, "next_attempt_at": None})
        )
        self.db.flush()
        return count

    # --- In-App Notifications Fan-Out ---

    def create_notification(
        self, recipient_user_id: int, outbox_id: int, title: str, body: str
    ) -> Optional[Notification]:
        existing = (
            self.db.query(Notification)
            .filter(
                Notification.outbox_id == outbox_id,
                Notification.recipient_user_id == recipient_user_id,
            )
            .first()
        )
        if existing:
            return existing

        notif = Notification(
            recipient_user_id=recipient_user_id,
            outbox_id=outbox_id,
            title=title,
            body=body,
            created_at=datetime.utcnow(),
        )
        self.db.add(notif)
        self.db.flush()
        return notif

    def list_user_notifications(
        self, user_id: int, unread_only: bool = False, limit: int = 50
    ) -> List[Notification]:
        query = self.db.query(Notification).filter(Notification.recipient_user_id == user_id)
        if unread_only:
            query = query.filter(Notification.read_at.is_(None))
        return query.order_by(Notification.created_at.desc()).limit(limit).all()

    def mark_as_read(self, notification_id: int, user_id: int) -> bool:
        notif = (
            self.db.query(Notification)
            .filter(
                Notification.notification_id == notification_id,
                Notification.recipient_user_id == user_id,
            )
            .first()
        )
        if notif:
            notif.read_at = datetime.utcnow()
            self.db.flush()
            return True
        return False

    def mark_all_as_read(self, user_id: int) -> int:
        count = (
            self.db.query(Notification)
            .filter(Notification.recipient_user_id == user_id, Notification.read_at.is_(None))
            .update({"read_at": datetime.utcnow()})
        )
        self.db.flush()
        return count
