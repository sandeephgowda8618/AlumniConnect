"""Projection of MySQL into the Neo4j graph.

MySQL is authoritative; the graph is a disposable copy (Relational Design Specification
10.13, Neo4j Graph Design 13). Every function here reads the current committed rows and
replaces what the graph holds, so running one twice, late or out of order is harmless.
"""

import logging
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.graph_client import (
    GraphUnavailable,
    InMemoryGraphEngine,
    Neo4jGraphEngine,
    graph_client,
)
from app.models.entities import (
    Company,
    Department,
    MentorAllocation,
    MentorDomainExpertise,
    MentorProfile,
    MentorshipDomain,
    MentorshipRequest,
    MentorSkill,
    Skill,
    StudentDomainInterest,
    StudentProfile,
    StudentSkill,
    UserAccount,
)
from app.repositories.notification_repository import NotificationRepository

logger = logging.getLogger("alumniconnect.projection")


def project_catalogue(db: Session, graph: InMemoryGraphEngine | None = None) -> None:
    graph = graph or graph_client.engine
    for department in db.query(Department):
        graph.upsert_department(
            department.department_id, department.department_name, department.department_code
        )
    for company in db.query(Company):
        graph.upsert_company(company.company_id, company.company_name, company.industry or "")
    for skill in db.query(Skill):
        graph.upsert_skill(skill.skill_id, skill.skill_name, skill.category or "")
    for domain in db.query(MentorshipDomain):
        graph.upsert_domain(domain.domain_id, domain.domain_name, domain.description or "")


def project_user(db: Session, user_id: int, graph: InMemoryGraphEngine | None = None) -> None:
    """Replace one person's node and every relationship their profile owns."""
    graph = graph or graph_client.engine
    user = db.get(UserAccount, user_id)
    if user is None:
        return
    graph.upsert_user(user.user_id, user.display_name, user.account_status)

    student = db.get(StudentProfile, user_id)
    if student is not None:
        graph.clear_profile_relationships("Student", user_id)
        graph.upsert_student(
            user_id,
            user_id,
            student.department_id,
            student.programme,
            student.expected_graduation_year or 0,
        )
        for skill in db.query(StudentSkill).filter_by(student_user_id=user_id):
            graph.set_student_skill(
                user_id, skill.skill_id, skill.proficiency_level, float(skill.years_experience or 0)
            )
        for interest in db.query(StudentDomainInterest).filter_by(student_user_id=user_id):
            graph.set_student_domain_interest(user_id, interest.domain_id, interest.priority_order)
        allocations = (
            db.query(MentorAllocation.allocation_id, MentorshipRequest.mentor_user_id)
            .join(MentorshipRequest, MentorshipRequest.request_id == MentorAllocation.request_id)
            .filter(MentorshipRequest.student_user_id == user_id)
        )
        for allocation_id, mentor_id in allocations:
            graph.record_mentored_by(user_id, mentor_id, allocation_id)

    mentor = db.get(MentorProfile, user_id)
    if mentor is not None:
        graph.clear_profile_relationships("Mentor", user_id)
        graph.upsert_mentor(
            user_id,
            user_id,
            mentor.alumni_department_id,
            mentor.current_company_id,
            mentor.job_title,
            float(mentor.years_experience or 0),
        )
        for skill in db.query(MentorSkill).filter_by(mentor_user_id=user_id):
            graph.set_mentor_skill(
                user_id, skill.skill_id, skill.proficiency_level, float(skill.years_experience or 0)
            )
        for expertise in db.query(MentorDomainExpertise).filter_by(mentor_user_id=user_id):
            graph.set_mentor_domain_expertise(
                user_id, expertise.domain_id, expertise.expertise_level, expertise.is_primary
            )


def project_everything(db: Session, graph: InMemoryGraphEngine) -> int:
    graph.clear()
    project_catalogue(db, graph)
    # Mentors first: a student's MENTORED_BY relationship needs the mentor's node.
    mentors = [row[0] for row in db.query(MentorProfile.user_id)]
    others = [row[0] for row in db.query(UserAccount.user_id) if row[0] not in set(mentors)]
    for user_id in mentors + others:
        project_user(db, user_id, graph)
    return len(mentors) + len(others)


def load_local_graph(db: Session) -> None:
    """Fill this process's fallback graph without touching the shared Neo4j database."""
    memory = InMemoryGraphEngine()
    project_everything(db, memory)
    graph_client.engine.g = memory.g


def announce_profile_change(db: Session, user_id: int) -> None:
    """Queue a projection in the caller's transaction, so the change cannot be lost."""
    NotificationRepository(db).create_outbox_event(
        aggregate_type="USER_ACCOUNT",
        aggregate_id=user_id,
        event_type="PROFILE_CHANGED",
        payload={"user_id": user_id},
        dedupe_key=f"outbox:profile:{user_id}:{uuid4().hex}",
    )


def project_now(db: Session, *user_ids: int) -> None:
    """Refresh people straight after a commit so their next search is up to date.

    Best effort only. The outbox event written in the same transaction is what guarantees
    the projection, so a failure here must not fail a request that has already committed.
    """
    try:
        for user_id in user_ids:
            project_user(db, user_id)
    except GraphUnavailable:
        logger.warning("Neo4j unavailable; projection left to the outbox worker")


def project_catalogue_now(db: Session) -> None:
    """Best effort. A catalogue entry missed during an outage is added by the next rebuild."""
    try:
        project_catalogue(db)
    except GraphUnavailable:
        logger.warning("Neo4j unavailable; run app.db.rebuild_projection to add the new entry")


def rebuild_projection(db: Session) -> int:
    """Discard the graph and rebuild it from MySQL. Raises GraphUnavailable if it cannot."""
    engine = graph_client.engine
    if isinstance(engine, Neo4jGraphEngine) and not graph_client.is_live:
        raise GraphUnavailable("Neo4j is unavailable; nothing was rebuilt")
    return project_everything(db, engine)
