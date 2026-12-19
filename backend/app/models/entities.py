"""AlumniConnect Authoritative SQLAlchemy Entities
Defines all 25 relational tables according to the Relational Design Specification Version 1.2.
"""

from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    SmallInteger,
    String,
    Text,
    Boolean,
    Numeric,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    JSON,
    Computed,
    Index,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, TINYINT
from sqlalchemy.orm import relationship

from app.core.database import Base

# Types required by the Relational Design Specification, section 9.
UnsignedBigInt = BIGINT(unsigned=True)
PreciseDateTime = DATETIME(fsp=6)


def pk_column():
    """Generates a MySQL BIGINT AUTO_INCREMENT primary key column."""
    return Column(UnsignedBigInt, primary_key=True, autoincrement=True)


# 1. Reference and Identity


class Role(Base):
    __tablename__ = "role"

    role_id = pk_column()
    role_code = Column(String(30), unique=True, nullable=False)
    role_name = Column(String(80), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, server_default="1")

    users = relationship("UserAccount", back_populates="role")


class Department(Base):
    __tablename__ = "department"

    department_id = pk_column()
    department_code = Column(String(30), nullable=False)
    department_name = Column(String(120), nullable=False)
    institution_name = Column(String(160), nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_name", "department_code", name="uq_dept_institution_code"),
    )

    students = relationship("StudentProfile", back_populates="department")
    mentors = relationship("MentorProfile", back_populates="department")


class Company(Base):
    __tablename__ = "company"

    company_id = pk_column()
    company_name = Column(String(180), nullable=False)
    website_url = Column(String(255), nullable=True)
    industry = Column(String(100), nullable=True)

    mentors = relationship("MentorProfile", back_populates="company")


class UserAccount(Base):
    __tablename__ = "user_account"

    user_id = pk_column()
    role_id = Column(
        UnsignedBigInt, ForeignKey("role.role_id", ondelete="RESTRICT"), nullable=False
    )
    email = Column(String(254), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(120), nullable=False)
    account_status = Column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    updated_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
    )
    last_login_at = Column(PreciseDateTime, nullable=True)

    __table_args__ = (
        Index("ix_user_role_status", "role_id", "account_status"),
        CheckConstraint(
            "account_status IN ('ACTIVE','SUSPENDED','DEACTIVATED')", name="chk_user_status"
        ),
    )

    role = relationship("Role", back_populates="users")
    student_profile = relationship(
        "StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    mentor_profile = relationship(
        "MentorProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    notifications = relationship(
        "Notification", back_populates="recipient", cascade="all, delete-orphan"
    )


# 2. Profiles


class StudentProfile(Base):
    __tablename__ = "student_profile"

    user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), primary_key=True
    )
    student_number = Column(String(50), unique=True, nullable=False)
    department_id = Column(
        UnsignedBigInt, ForeignKey("department.department_id", ondelete="RESTRICT"), nullable=False
    )
    programme = Column(String(120), nullable=False)
    batch_year = Column(SmallInteger, nullable=False)
    expected_graduation_year = Column(SmallInteger, nullable=True)
    career_goal = Column(Text, nullable=True)
    bio = Column(Text, nullable=True)

    user = relationship("UserAccount", back_populates="student_profile")
    department = relationship("Department", back_populates="students")
    skills = relationship("StudentSkill", back_populates="student", cascade="all, delete-orphan")
    domain_interests = relationship(
        "StudentDomainInterest", back_populates="student", cascade="all, delete-orphan"
    )
    requests = relationship(
        "MentorshipRequest",
        foreign_keys="MentorshipRequest.student_user_id",
        back_populates="student",
    )


class MentorProfile(Base):
    __tablename__ = "mentor_profile"

    user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), primary_key=True
    )
    alumni_identifier = Column(String(60), unique=True, nullable=True)
    alumni_department_id = Column(
        UnsignedBigInt, ForeignKey("department.department_id", ondelete="RESTRICT"), nullable=False
    )
    current_company_id = Column(
        UnsignedBigInt, ForeignKey("company.company_id", ondelete="RESTRICT"), nullable=True
    )
    job_title = Column(String(120), nullable=False)
    years_experience = Column(Numeric(4, 1), default=0.0, nullable=False, server_default="0.0")
    max_active_mentees = Column(SmallInteger, default=1, nullable=False, server_default="1")
    accepting_requests = Column(Boolean, default=True, nullable=False, server_default="1")
    professional_summary = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_mentor_accepting_experience", "accepting_requests", "years_experience"),
        CheckConstraint("years_experience >= 0", name="chk_mentor_experience"),
        CheckConstraint("max_active_mentees >= 0", name="chk_mentor_capacity"),
    )

    user = relationship("UserAccount", back_populates="mentor_profile")
    department = relationship("Department", back_populates="mentors")
    company = relationship("Company", back_populates="mentors")
    skills = relationship("MentorSkill", back_populates="mentor", cascade="all, delete-orphan")
    domain_expertises = relationship(
        "MentorDomainExpertise", back_populates="mentor", cascade="all, delete-orphan"
    )
    availabilities = relationship("MentorAvailability", back_populates="mentor")
    requests = relationship(
        "MentorshipRequest",
        foreign_keys="MentorshipRequest.mentor_user_id",
        back_populates="mentor",
    )


# 3. Skills and Domains


class Skill(Base):
    __tablename__ = "skill"

    skill_id = pk_column()
    skill_name = Column(String(100), unique=True, nullable=False)
    category = Column(String(80), nullable=True)
    description = Column(Text, nullable=True)


class MentorshipDomain(Base):
    __tablename__ = "mentorship_domain"

    domain_id = pk_column()
    domain_name = Column(String(120), unique=True, nullable=False)
    description = Column(Text, nullable=True)


class StudentSkill(Base):
    __tablename__ = "student_skill"

    student_user_id = Column(
        UnsignedBigInt, ForeignKey("student_profile.user_id", ondelete="CASCADE"), primary_key=True
    )
    skill_id = Column(
        UnsignedBigInt, ForeignKey("skill.skill_id", ondelete="RESTRICT"), primary_key=True
    )
    proficiency_level = Column(String(20), nullable=False)
    years_experience = Column(Numeric(4, 1), nullable=True)
    added_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    __table_args__ = (
        Index("ix_studentskill_skill", "skill_id", "student_user_id"),
        CheckConstraint(
            "years_experience IS NULL OR years_experience >= 0", name="chk_studentskill_exp"
        ),
    )

    student = relationship("StudentProfile", back_populates="skills")
    skill = relationship("Skill")


class MentorSkill(Base):
    __tablename__ = "mentor_skill"

    mentor_user_id = Column(
        UnsignedBigInt, ForeignKey("mentor_profile.user_id", ondelete="CASCADE"), primary_key=True
    )
    skill_id = Column(
        UnsignedBigInt, ForeignKey("skill.skill_id", ondelete="RESTRICT"), primary_key=True
    )
    proficiency_level = Column(String(20), nullable=False)
    years_experience = Column(Numeric(4, 1), nullable=True)
    added_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    __table_args__ = (
        Index("ix_mentorskill_skill", "skill_id", "mentor_user_id"),
        CheckConstraint(
            "years_experience IS NULL OR years_experience >= 0", name="chk_mentorskill_exp"
        ),
    )

    mentor = relationship("MentorProfile", back_populates="skills")
    skill = relationship("Skill")


class StudentDomainInterest(Base):
    __tablename__ = "student_domain_interest"

    student_user_id = Column(
        UnsignedBigInt, ForeignKey("student_profile.user_id", ondelete="CASCADE"), primary_key=True
    )
    domain_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_domain.domain_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    priority_order = Column(SmallInteger, nullable=False)
    interest_notes = Column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("priority_order > 0", name="chk_studentdomain_priority"),
        UniqueConstraint("student_user_id", "priority_order", name="uq_student_domain_priority"),
    )

    student = relationship("StudentProfile", back_populates="domain_interests")
    domain = relationship("MentorshipDomain")


class MentorDomainExpertise(Base):
    __tablename__ = "mentor_domain_expertise"

    mentor_user_id = Column(
        UnsignedBigInt, ForeignKey("mentor_profile.user_id", ondelete="CASCADE"), primary_key=True
    )
    domain_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_domain.domain_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    expertise_level = Column(String(20), nullable=False)
    years_experience = Column(Numeric(4, 1), nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False, server_default="0")

    __table_args__ = (
        CheckConstraint(
            "years_experience IS NULL OR years_experience >= 0", name="chk_mentordomain_exp"
        ),
    )

    mentor = relationship("MentorProfile", back_populates="domain_expertises")
    domain = relationship("MentorshipDomain")


# 4. Mentorship Lifecycle & Recommendations


class MentorshipRequest(Base):
    __tablename__ = "mentorship_request"

    request_id = pk_column()
    student_user_id = Column(
        UnsignedBigInt, ForeignKey("student_profile.user_id", ondelete="RESTRICT"), nullable=False
    )
    mentor_user_id = Column(
        UnsignedBigInt, ForeignKey("mentor_profile.user_id", ondelete="RESTRICT"), nullable=False
    )
    domain_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_domain.domain_id", ondelete="RESTRICT"),
        nullable=False,
    )
    request_message = Column(Text, nullable=False)
    career_goal_snapshot = Column(Text, nullable=True)
    request_status = Column(String(20), default="PENDING", nullable=False, server_default="PENDING")
    submitted_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    decision_at = Column(PreciseDateTime, nullable=True)
    decided_by_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), nullable=True
    )
    decision_reason = Column(String(120), nullable=True)
    response_note = Column(Text, nullable=True)
    idempotency_key = Column(String(100), unique=True, nullable=True)
    # Non-null only while PENDING, so the unique key allows one open request per
    # student/mentor/domain while keeping any number of decided ones.
    pending_request_key = Column(
        String(100),
        Computed(
            "CASE WHEN request_status = 'PENDING' "
            "THEN CONCAT(student_user_id, ':', mentor_user_id, ':', domain_id) ELSE NULL END",
            persisted=True,
        ),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "request_status IN ('PENDING','ACCEPTED','REJECTED','CANCELLED')",
            name="chk_request_status",
        ),
        CheckConstraint(
            "(request_status = 'PENDING' AND decision_at IS NULL AND decided_by_user_id IS NULL) OR (request_status <> 'PENDING' AND decision_at IS NOT NULL AND decided_by_user_id IS NOT NULL)",
            name="chk_request_decision_metadata",
        ),
        UniqueConstraint("pending_request_key", name="uq_pending_request_guard"),
        Index("ix_request_student_status", "student_user_id", "request_status", "submitted_at"),
        Index("ix_request_mentor_status", "mentor_user_id", "request_status", "submitted_at"),
    )

    student = relationship(
        "StudentProfile", foreign_keys=[student_user_id], back_populates="requests"
    )
    mentor = relationship("MentorProfile", foreign_keys=[mentor_user_id], back_populates="requests")
    domain = relationship("MentorshipDomain")
    allocation = relationship("MentorAllocation", back_populates="request", uselist=False)


class RecommendationRun(Base):
    __tablename__ = "recommendation_run"

    run_id = pk_column()
    student_user_id = Column(
        UnsignedBigInt, ForeignKey("student_profile.user_id", ondelete="CASCADE"), nullable=False
    )
    input_goal = Column(Text, nullable=True)
    algorithm_version = Column(String(40), nullable=False)
    profile_version = Column(String(40), nullable=True)
    filter_snapshot = Column(JSON, nullable=True)
    executed_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    recommendations = relationship(
        "RecommendedMentor", back_populates="run", cascade="all, delete-orphan"
    )


class RecommendedMentor(Base):
    __tablename__ = "recommended_mentor"

    recommendation_id = pk_column()
    run_id = Column(
        UnsignedBigInt, ForeignKey("recommendation_run.run_id", ondelete="CASCADE"), nullable=False
    )
    mentor_user_id = Column(
        UnsignedBigInt, ForeignKey("mentor_profile.user_id", ondelete="RESTRICT"), nullable=False
    )
    rank_position = Column(SmallInteger, nullable=False)
    score = Column(Numeric(7, 4), nullable=False)
    eligibility_status = Column(String(20), nullable=False)
    explanation_text = Column(Text, nullable=True)
    created_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    __table_args__ = (
        CheckConstraint("rank_position > 0", name="chk_recmentor_rank"),
        CheckConstraint("score >= 0", name="chk_recmentor_score"),
        UniqueConstraint("run_id", "mentor_user_id", name="uq_rec_run_mentor"),
        UniqueConstraint("run_id", "rank_position", name="uq_rec_run_rank"),
    )

    run = relationship("RecommendationRun", back_populates="recommendations")
    mentor = relationship("MentorProfile")


class MentorAllocation(Base):
    __tablename__ = "mentor_allocation"

    allocation_id = pk_column()
    request_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_request.request_id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    allocation_status = Column(
        String(20), default="ACTIVE", nullable=False, server_default="ACTIVE"
    )
    allocated_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    ended_at = Column(PreciseDateTime, nullable=True)
    ended_by_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), nullable=True
    )
    termination_reason = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_allocation_status", "allocation_status"),
        CheckConstraint("allocation_status IN ('ACTIVE','ENDED')", name="chk_allocation_status"),
        CheckConstraint(
            "(allocation_status = 'ACTIVE' AND ended_at IS NULL) OR (allocation_status = 'ENDED' AND ended_at IS NOT NULL)",
            name="chk_allocation_end",
        ),
    )

    request = relationship("MentorshipRequest", back_populates="allocation")
    bookings = relationship("Booking", back_populates="allocation")


# 5. Availability, Booking and Sessions


class MentorAvailability(Base):
    __tablename__ = "mentor_availability"

    availability_id = pk_column()
    mentor_user_id = Column(
        UnsignedBigInt, ForeignKey("mentor_profile.user_id", ondelete="RESTRICT"), nullable=False
    )
    starts_at = Column(PreciseDateTime, nullable=False)
    ends_at = Column(PreciseDateTime, nullable=False)
    slot_status = Column(String(20), default="OPEN", nullable=False, server_default="OPEN")
    created_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="chk_slot_interval"),
        CheckConstraint(
            "slot_status IN ('OPEN','BOOKED','BLOCKED','EXPIRED')", name="chk_slot_status"
        ),
        Index("ix_availability_mentor_time", "mentor_user_id", "starts_at", "slot_status"),
        UniqueConstraint("mentor_user_id", "starts_at", "ends_at", name="uq_mentor_slot_interval"),
    )

    mentor = relationship("MentorProfile", back_populates="availabilities")
    bookings = relationship("Booking", back_populates="availability")


class Booking(Base):
    __tablename__ = "booking"

    booking_id = pk_column()
    allocation_id = Column(
        UnsignedBigInt,
        ForeignKey("mentor_allocation.allocation_id", ondelete="RESTRICT"),
        nullable=False,
    )
    availability_id = Column(
        UnsignedBigInt,
        ForeignKey("mentor_availability.availability_id", ondelete="RESTRICT"),
        nullable=False,
    )
    booking_type = Column(
        String(30), default="MENTORSHIP", nullable=False, server_default="MENTORSHIP"
    )
    booking_status = Column(
        String(20), default="CONFIRMED", nullable=False, server_default="CONFIRMED"
    )
    booked_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    cancelled_at = Column(PreciseDateTime, nullable=True)
    cancelled_by_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), nullable=True
    )
    cancellation_reason = Column(Text, nullable=True)
    idempotency_key = Column(String(100), unique=True, nullable=False)
    # Non-null only while CONFIRMED: the database itself refuses a second live booking.
    active_availability_id = Column(
        UnsignedBigInt,
        Computed(
            "CASE WHEN booking_status = 'CONFIRMED' THEN availability_id ELSE NULL END",
            persisted=True,
        ),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint("booking_type IN ('MENTORSHIP','MOCK_INTERVIEW')", name="chk_booking_type"),
        CheckConstraint("booking_status IN ('CONFIRMED','CANCELLED')", name="chk_booking_status"),
        CheckConstraint(
            "(booking_status = 'CONFIRMED' AND cancelled_at IS NULL) OR (booking_status = 'CANCELLED' AND cancelled_at IS NOT NULL)",
            name="chk_booking_cancellation",
        ),
        UniqueConstraint("active_availability_id", name="uq_booking_active_slot"),
        Index("ix_booking_allocation_status", "allocation_id", "booking_status"),
    )

    allocation = relationship("MentorAllocation", back_populates="bookings")
    availability = relationship("MentorAvailability", back_populates="bookings")
    session = relationship("MentorshipSession", back_populates="booking", uselist=False)


class MentorshipSession(Base):
    __tablename__ = "mentorship_session"

    session_id = pk_column()
    booking_id = Column(
        UnsignedBigInt,
        ForeignKey("booking.booking_id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    session_status = Column(
        String(20), default="SCHEDULED", nullable=False, server_default="SCHEDULED"
    )
    actual_start_at = Column(PreciseDateTime, nullable=True)
    actual_end_at = Column(PreciseDateTime, nullable=True)
    discussion_summary = Column(Text, nullable=True)
    performance_observations = Column(Text, nullable=True)
    improvement_areas = Column(Text, nullable=True)
    next_steps = Column(Text, nullable=True)
    preparation_recommendation = Column(Text, nullable=True)
    recorded_at = Column(PreciseDateTime, nullable=True)
    recorded_by_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        Index("ix_session_status_start", "session_status", "actual_start_at"),
        CheckConstraint(
            "session_status IN ('SCHEDULED','COMPLETED','CANCELLED','NO_SHOW')",
            name="chk_session_status",
        ),
        CheckConstraint(
            "actual_end_at IS NULL OR actual_start_at IS NULL OR actual_end_at >= actual_start_at",
            name="chk_session_times",
        ),
    )

    booking = relationship("Booking", back_populates="session")
    skill_assessments = relationship(
        "SessionSkillAssessment", back_populates="session", cascade="all, delete-orphan"
    )
    feedback = relationship("SessionFeedback", back_populates="session")
    review = relationship("MentorReview", back_populates="session", uselist=False)


class SessionSkillAssessment(Base):
    __tablename__ = "session_skill_assessment"

    session_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_session.session_id", ondelete="CASCADE"),
        primary_key=True,
    )
    skill_id = Column(
        UnsignedBigInt, ForeignKey("skill.skill_id", ondelete="RESTRICT"), primary_key=True
    )
    assessment_result = Column(String(30), nullable=False)
    assessment_notes = Column(Text, nullable=True)

    session = relationship("MentorshipSession", back_populates="skill_assessments")
    skill = relationship("Skill")


# 6. Feedback, Reviews, Notifications and Audit


class SessionFeedback(Base):
    __tablename__ = "session_feedback"

    feedback_id = pk_column()
    session_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_session.session_id", ondelete="CASCADE"),
        nullable=False,
    )
    submitted_by_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), nullable=False
    )
    communication_rating = Column(TINYINT, nullable=True)
    helpfulness_rating = Column(TINYINT, nullable=True)
    technical_preparation_rating = Column(TINYINT, nullable=True)
    comments = Column(Text, nullable=True)
    submitted_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    __table_args__ = (
        CheckConstraint(
            "communication_rating IS NULL OR communication_rating BETWEEN 1 AND 5",
            name="chk_comm_rating",
        ),
        CheckConstraint(
            "helpfulness_rating IS NULL OR helpfulness_rating BETWEEN 1 AND 5",
            name="chk_help_rating",
        ),
        CheckConstraint(
            "technical_preparation_rating IS NULL OR technical_preparation_rating BETWEEN 1 AND 5",
            name="chk_prep_rating",
        ),
        UniqueConstraint("session_id", "submitted_by_user_id", name="uq_feedback_session_user"),
    )

    session = relationship("MentorshipSession", back_populates="feedback")
    submitted_by = relationship("UserAccount")


class MentorReview(Base):
    __tablename__ = "mentor_review"

    review_id = pk_column()
    session_id = Column(
        UnsignedBigInt,
        ForeignKey("mentorship_session.session_id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    rating = Column(TINYINT, nullable=False)
    review_text = Column(Text, nullable=True)
    submitted_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )

    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="chk_mentor_review_rating"),)

    session = relationship("MentorshipSession", back_populates="review")


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"

    outbox_id = pk_column()
    aggregate_type = Column(String(40), nullable=False)
    aggregate_id = Column(UnsignedBigInt, nullable=False)
    event_type = Column(String(60), nullable=False)
    payload_json = Column(JSON, nullable=False)
    delivery_status = Column(
        String(20), default="PENDING", nullable=False, server_default="PENDING"
    )
    attempt_count = Column(Integer, default=0, server_default="0", nullable=False)
    created_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    next_attempt_at = Column(PreciseDateTime, nullable=True)
    processed_at = Column(PreciseDateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    dedupe_key = Column(String(160), unique=True, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "delivery_status IN ('PENDING','PROCESSING','SENT','FAILED')", name="chk_outbox_status"
        ),
        Index("ix_outbox_delivery", "delivery_status", "next_attempt_at", "created_at"),
    )


class Notification(Base):
    __tablename__ = "notification"

    notification_id = pk_column()
    recipient_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="RESTRICT"), nullable=False
    )
    outbox_id = Column(
        UnsignedBigInt,
        ForeignKey("notification_outbox.outbox_id", ondelete="RESTRICT"),
        nullable=False,
    )
    title = Column(String(180), nullable=False)
    body = Column(Text, nullable=False)
    created_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    read_at = Column(PreciseDateTime, nullable=True)

    __table_args__ = (
        Index("ix_notification_inbox", "recipient_user_id", "read_at", "created_at"),
        UniqueConstraint("outbox_id", "recipient_user_id", name="uq_notification_outbox_recipient"),
    )

    recipient = relationship("UserAccount", back_populates="notifications")
    outbox = relationship("NotificationOutbox")


class AuditLog(Base):
    __tablename__ = "audit_log"

    audit_id = pk_column()
    actor_user_id = Column(
        UnsignedBigInt, ForeignKey("user_account.user_id", ondelete="SET NULL"), nullable=True
    )
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(UnsignedBigInt, nullable=False)
    action = Column(String(40), nullable=False)
    old_values_json = Column(JSON, nullable=True)
    new_values_json = Column(JSON, nullable=True)
    occurred_at = Column(
        PreciseDateTime,
        default=datetime.utcnow,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
    correlation_id = Column(String(80), nullable=True)

    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id", "occurred_at"),)

    actor = relationship("UserAccount")
