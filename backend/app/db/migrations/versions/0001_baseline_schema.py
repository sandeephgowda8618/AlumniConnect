"""baseline schema

Frozen copy of the tables that Base.metadata.create_all() built before migrations existed.
Databases created that way are stamped with this revision, not rebuilt.

Revision ID: 0001
Revises:
Create Date: 2026-12-19 17:45:24.607900
"""

from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "company",
        sa.Column("company_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("company_name", sa.String(length=180), nullable=False),
        sa.Column("website_url", sa.String(length=255), nullable=True),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.PrimaryKeyConstraint("company_id"),
    )
    op.create_table(
        "department",
        sa.Column("department_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("department_code", sa.String(length=30), nullable=False),
        sa.Column("department_name", sa.String(length=120), nullable=False),
        sa.Column("institution_name", sa.String(length=160), nullable=False),
        sa.PrimaryKeyConstraint("department_id"),
        sa.UniqueConstraint("institution_name", "department_code", name="uq_dept_institution_code"),
    )
    op.create_table(
        "mentorship_domain",
        sa.Column("domain_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("domain_name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("domain_id"),
        sa.UniqueConstraint("domain_name"),
    )
    op.create_table(
        "notification_outbox",
        sa.Column("outbox_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("aggregate_type", sa.String(length=40), nullable=False),
        sa.Column("aggregate_id", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("delivery_status", sa.String(length=20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("dedupe_key", sa.String(length=160), nullable=False),
        sa.PrimaryKeyConstraint("outbox_id"),
        sa.UniqueConstraint("dedupe_key"),
    )
    op.create_table(
        "role",
        sa.Column("role_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("role_code", sa.String(length=30), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("role_id"),
        sa.UniqueConstraint("role_code"),
    )
    op.create_table(
        "skill",
        sa.Column("skill_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("skill_name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("skill_id"),
        sa.UniqueConstraint("skill_name"),
    )
    op.create_table(
        "user_account",
        sa.Column("user_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("account_status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["role_id"], ["role.role_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "audit_log",
        sa.Column("audit_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("actor_user_id", sa.BigInteger(), nullable=True),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("old_values_json", sa.JSON(), nullable=True),
        sa.Column("new_values_json", sa.JSON(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("correlation_id", sa.String(length=80), nullable=True),
        sa.ForeignKeyConstraint(["actor_user_id"], ["user_account.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("audit_id"),
    )
    op.create_table(
        "mentor_profile",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("alumni_identifier", sa.String(length=60), nullable=True),
        sa.Column("alumni_department_id", sa.BigInteger(), nullable=False),
        sa.Column("current_company_id", sa.BigInteger(), nullable=True),
        sa.Column("job_title", sa.String(length=120), nullable=False),
        sa.Column("years_experience", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("max_active_mentees", sa.SmallInteger(), nullable=False),
        sa.Column("accepting_requests", sa.Boolean(), nullable=False),
        sa.Column("professional_summary", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["alumni_department_id"], ["department.department_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["current_company_id"], ["company.company_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("alumni_identifier"),
    )
    op.create_table(
        "notification",
        sa.Column("notification_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("recipient_user_id", sa.BigInteger(), nullable=False),
        sa.Column("outbox_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["outbox_id"], ["notification_outbox.outbox_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"], ["user_account.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("notification_id"),
        sa.UniqueConstraint(
            "outbox_id", "recipient_user_id", name="uq_notification_outbox_recipient"
        ),
    )
    op.create_table(
        "student_profile",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("student_number", sa.String(length=50), nullable=False),
        sa.Column("department_id", sa.BigInteger(), nullable=False),
        sa.Column("programme", sa.String(length=120), nullable=False),
        sa.Column("batch_year", sa.SmallInteger(), nullable=False),
        sa.Column("expected_graduation_year", sa.SmallInteger(), nullable=True),
        sa.Column("career_goal", sa.Text(), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["department_id"], ["department.department_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user_account.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("student_number"),
    )
    op.create_table(
        "mentor_availability",
        sa.Column("availability_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("mentor_user_id", sa.BigInteger(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("slot_status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["mentor_user_id"], ["mentor_profile.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("availability_id"),
        sa.UniqueConstraint(
            "mentor_user_id", "starts_at", "ends_at", name="uq_mentor_slot_interval"
        ),
    )
    op.create_table(
        "mentor_domain_expertise",
        sa.Column("mentor_user_id", sa.BigInteger(), nullable=False),
        sa.Column("domain_id", sa.BigInteger(), nullable=False),
        sa.Column("expertise_level", sa.String(length=20), nullable=False),
        sa.Column("years_experience", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["domain_id"], ["mentorship_domain.domain_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["mentor_user_id"], ["mentor_profile.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("mentor_user_id", "domain_id"),
    )
    op.create_table(
        "mentor_skill",
        sa.Column("mentor_user_id", sa.BigInteger(), nullable=False),
        sa.Column("skill_id", sa.BigInteger(), nullable=False),
        sa.Column("proficiency_level", sa.String(length=20), nullable=False),
        sa.Column("years_experience", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("added_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["mentor_user_id"], ["mentor_profile.user_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["skill_id"], ["skill.skill_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("mentor_user_id", "skill_id"),
    )
    op.create_table(
        "mentorship_request",
        sa.Column("request_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("student_user_id", sa.BigInteger(), nullable=False),
        sa.Column("mentor_user_id", sa.BigInteger(), nullable=False),
        sa.Column("domain_id", sa.BigInteger(), nullable=False),
        sa.Column("request_message", sa.Text(), nullable=False),
        sa.Column("career_goal_snapshot", sa.Text(), nullable=True),
        sa.Column("request_status", sa.String(length=20), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.Column("decision_at", sa.DateTime(), nullable=True),
        sa.Column("decided_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("decision_reason", sa.String(length=120), nullable=True),
        sa.Column("response_note", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=100), nullable=True),
        sa.ForeignKeyConstraint(
            ["decided_by_user_id"], ["user_account.user_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["domain_id"], ["mentorship_domain.domain_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["mentor_user_id"], ["mentor_profile.user_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["student_user_id"], ["student_profile.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("request_id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_table(
        "recommendation_run",
        sa.Column("run_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("student_user_id", sa.BigInteger(), nullable=False),
        sa.Column("input_goal", sa.Text(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=40), nullable=False),
        sa.Column("profile_version", sa.String(length=40), nullable=True),
        sa.Column("filter_snapshot", sa.JSON(), nullable=True),
        sa.Column("executed_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_user_id"], ["student_profile.user_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_table(
        "student_domain_interest",
        sa.Column("student_user_id", sa.BigInteger(), nullable=False),
        sa.Column("domain_id", sa.BigInteger(), nullable=False),
        sa.Column("priority_order", sa.SmallInteger(), nullable=False),
        sa.Column("interest_notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["domain_id"], ["mentorship_domain.domain_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["student_user_id"], ["student_profile.user_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("student_user_id", "domain_id"),
        sa.UniqueConstraint("student_user_id", "priority_order", name="uq_student_domain_priority"),
    )
    op.create_table(
        "student_skill",
        sa.Column("student_user_id", sa.BigInteger(), nullable=False),
        sa.Column("skill_id", sa.BigInteger(), nullable=False),
        sa.Column("proficiency_level", sa.String(length=20), nullable=False),
        sa.Column("years_experience", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("added_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["skill_id"], ["skill.skill_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["student_user_id"], ["student_profile.user_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("student_user_id", "skill_id"),
    )
    op.create_table(
        "mentor_allocation",
        sa.Column("allocation_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("request_id", sa.BigInteger(), nullable=False),
        sa.Column("allocation_status", sa.String(length=20), nullable=False),
        sa.Column("allocated_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("ended_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("termination_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["ended_by_user_id"], ["user_account.user_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["request_id"], ["mentorship_request.request_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("allocation_id"),
        sa.UniqueConstraint("request_id"),
    )
    op.create_table(
        "recommended_mentor",
        sa.Column("recommendation_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("mentor_user_id", sa.BigInteger(), nullable=False),
        sa.Column("rank_position", sa.SmallInteger(), nullable=False),
        sa.Column("score", sa.Numeric(precision=7, scale=4), nullable=False),
        sa.Column("eligibility_status", sa.String(length=20), nullable=False),
        sa.Column("explanation_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["mentor_user_id"], ["mentor_profile.user_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["run_id"], ["recommendation_run.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("recommendation_id"),
        sa.UniqueConstraint("run_id", "mentor_user_id", name="uq_rec_run_mentor"),
        sa.UniqueConstraint("run_id", "rank_position", name="uq_rec_run_rank"),
    )
    op.create_table(
        "booking",
        sa.Column("booking_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("allocation_id", sa.BigInteger(), nullable=False),
        sa.Column("availability_id", sa.BigInteger(), nullable=False),
        sa.Column("booking_type", sa.String(length=30), nullable=False),
        sa.Column("booking_status", sa.String(length=20), nullable=False),
        sa.Column("booked_at", sa.DateTime(), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(
            ["allocation_id"], ["mentor_allocation.allocation_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["availability_id"], ["mentor_availability.availability_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_user_id"], ["user_account.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("booking_id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_table(
        "mentorship_session",
        sa.Column("session_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("booking_id", sa.BigInteger(), nullable=False),
        sa.Column("session_status", sa.String(length=20), nullable=False),
        sa.Column("actual_start_at", sa.DateTime(), nullable=True),
        sa.Column("actual_end_at", sa.DateTime(), nullable=True),
        sa.Column("discussion_summary", sa.Text(), nullable=True),
        sa.Column("performance_observations", sa.Text(), nullable=True),
        sa.Column("improvement_areas", sa.Text(), nullable=True),
        sa.Column("next_steps", sa.Text(), nullable=True),
        sa.Column("preparation_recommendation", sa.Text(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(), nullable=True),
        sa.Column("recorded_by_user_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(["booking_id"], ["booking.booking_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["recorded_by_user_id"], ["user_account.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("session_id"),
        sa.UniqueConstraint("booking_id"),
    )
    op.create_table(
        "mentor_review",
        sa.Column("review_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.BigInteger(), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("review_text", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="chk_mentor_review_rating"),
        sa.ForeignKeyConstraint(
            ["session_id"], ["mentorship_session.session_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("review_id"),
        sa.UniqueConstraint("session_id"),
    )
    op.create_table(
        "session_feedback",
        sa.Column("feedback_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.BigInteger(), nullable=False),
        sa.Column("submitted_by_user_id", sa.BigInteger(), nullable=False),
        sa.Column("communication_rating", sa.SmallInteger(), nullable=True),
        sa.Column("helpfulness_rating", sa.SmallInteger(), nullable=True),
        sa.Column("technical_preparation_rating", sa.SmallInteger(), nullable=True),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["mentorship_session.session_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"], ["user_account.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("feedback_id"),
        sa.UniqueConstraint("session_id", "submitted_by_user_id", name="uq_feedback_session_user"),
    )
    op.create_table(
        "session_skill_assessment",
        sa.Column("session_id", sa.BigInteger(), nullable=False),
        sa.Column("skill_id", sa.BigInteger(), nullable=False),
        sa.Column("assessment_result", sa.String(length=30), nullable=False),
        sa.Column("assessment_notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["session_id"], ["mentorship_session.session_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["skill_id"], ["skill.skill_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("session_id", "skill_id"),
    )


def downgrade() -> None:
    # Reverting the baseline would drop every table and all data. Restore a backup instead.
    raise NotImplementedError("The baseline cannot be downgraded; restore from a backup.")
