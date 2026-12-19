"""AlumniConnect Administrator Portal Endpoints"""

from datetime import timezone
from typing import Annotated, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, StringConstraints

from app.core.database import get_db
from app.core.errors import ConflictError
from app.core.health import outbox_summary
from app.repositories.notification_repository import NotificationRepository
from app.services.cache_service import CacheService
from app.services.projection_service import (
    announce_profile_change,
    project_catalogue_now,
    project_now,
)
from app.api.deps import require_admin
from app.repositories.user_repository import UserRepository
from app.repositories.audit_repository import AuditRepository
from app.models.entities import UserAccount, Skill, MentorshipDomain

router = APIRouter()

CatalogueName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class AccountStatusUpdate(BaseModel):
    new_status: Literal["ACTIVE", "SUSPENDED", "DEACTIVATED"]
    reason: Optional[str] = Field(None, max_length=500)


class SkillCreate(BaseModel):
    skill_name: CatalogueName
    category: Optional[str] = Field(None, max_length=80)
    description: Optional[str] = None


class DomainCreate(BaseModel):
    domain_name: CatalogueName
    description: Optional[str] = None


@router.get("/users")
def list_users(
    role: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    current_admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin views all platform users with filtering."""
    query = db.query(UserAccount)
    if role:
        query = query.join(UserAccount.role).filter(UserAccount.role.has(role_code=role))
    if status_filter:
        query = query.filter(UserAccount.account_status == status_filter)
    users = query.all()
    return [
        {
            "user_id": u.user_id,
            "display_name": u.display_name,
            "email": u.email,
            "role": u.role.role_code if u.role else "STUDENT",
            "account_status": u.account_status,
            "created_at": u.created_at.replace(tzinfo=timezone.utc),
        }
        for u in users
    ]


@router.post("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    status_data: AccountStatusUpdate,
    current_admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin updates user account status (ACTIVE, SUSPENDED, DEACTIVATED)."""
    user_repo = UserRepository(db)
    audit_repo = AuditRepository(db)

    user = user_repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user_id == current_admin.user_id and status_data.new_status != "ACTIVE":
        raise ConflictError("Administrators cannot suspend their own account")

    old_status = user.account_status
    user.account_status = status_data.new_status
    db.flush()

    audit_repo.log_event(
        entity_type="USER_ACCOUNT",
        entity_id=user_id,
        action="STATUS_CHANGED",
        actor_user_id=current_admin.user_id,
        old_values={"account_status": old_status},
        new_values={"account_status": status_data.new_status, "reason": status_data.reason},
    )
    announce_profile_change(db, user_id)
    db.commit()
    CacheService.invalidate_mentor_profile(user_id)
    CacheService.invalidate_all_recommendations()
    project_now(db, user_id)
    return {"user_id": user_id, "new_status": user.account_status}


@router.post("/catalogues/skills", status_code=status.HTTP_201_CREATED)
def add_skill_catalogue(
    skill: SkillCreate,
    current_admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin adds a new technical skill to the canonical catalogue."""
    s = Skill(
        skill_name=skill.skill_name.strip(), category=skill.category, description=skill.description
    )
    db.add(s)
    db.commit()
    CacheService.invalidate_catalogues()
    project_catalogue_now(db)
    return {"skill_id": s.skill_id, "skill_name": s.skill_name}


@router.post("/catalogues/domains", status_code=status.HTTP_201_CREATED)
def add_domain_catalogue(
    domain: DomainCreate,
    current_admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin adds a new mentorship domain to the catalogue."""
    d = MentorshipDomain(domain_name=domain.domain_name.strip(), description=domain.description)
    db.add(d)
    db.commit()
    CacheService.invalidate_catalogues()
    project_catalogue_now(db)
    return {"domain_id": d.domain_id, "domain_name": d.domain_name}


@router.get("/audit-logs")
@router.get("/audit")
def view_audit_log(
    limit: int = Query(50, ge=1, le=200),
    entity_type: Optional[str] = Query(None),
    current_admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin views system audit logs for critical transactions."""
    audit_repo = AuditRepository(db)
    logs = audit_repo.list_audit_logs(limit=limit, entity_type=entity_type)
    return [
        {
            "audit_id": a.audit_id,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "action": a.action,
            "actor_user_id": a.actor_user_id,
            "actor_name": a.actor.display_name if a.actor else "System",
            "occurred_at": a.occurred_at.replace(tzinfo=timezone.utc),
            "old_values": a.old_values_json,
            "new_values": a.new_values_json,
        }
        for a in logs
    ]


@router.get("/outbox")
def view_outbox(current_admin: UserAccount = Depends(require_admin), db: Session = Depends(get_db)):
    """Delivery queue depth, age and failures, for monitoring."""
    return outbox_summary(db)


@router.post("/outbox/retry-failed")
def retry_failed_outbox_events(
    current_admin: UserAccount = Depends(require_admin), db: Session = Depends(get_db)
):
    """Queue permanently failed events again, after the cause has been fixed."""
    count = NotificationRepository(db).retry_failed_events()
    AuditRepository(db).log_event(
        entity_type="NOTIFICATION_OUTBOX",
        entity_id=0,
        action="FAILED_EVENTS_RETRIED",
        actor_user_id=current_admin.user_id,
        new_values={"count": count},
    )
    db.commit()
    return {"retried": count}
