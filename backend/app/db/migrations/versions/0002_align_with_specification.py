"""align the schema with the Relational Design Specification (sections 9 and 11.1)

Databases reach this revision in one of two shapes: built by create_all() (signed keys,
whole-second timestamps, no defaults, no guards) or by the old docker-compose schema.sql
mount (already as specified). Every step is therefore
skipped when the object already exists, which also makes a re-run safe after a partial
failure, because MySQL DDL is not transactional.

Revision ID: 0002
Revises: 0001
"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_OPTIONAL_YEARS = "years_experience IS NULL OR years_experience >= 0"

CHECKS = [
    (
        "user_account",
        "chk_user_status",
        "account_status IN ('ACTIVE','SUSPENDED','DEACTIVATED')",
    ),
    ("mentor_profile", "chk_mentor_experience", "years_experience >= 0"),
    ("mentor_profile", "chk_mentor_capacity", "max_active_mentees >= 0"),
    ("student_skill", "chk_studentskill_exp", _OPTIONAL_YEARS),
    ("mentor_skill", "chk_mentorskill_exp", _OPTIONAL_YEARS),
    ("student_domain_interest", "chk_studentdomain_priority", "priority_order > 0"),
    ("mentor_domain_expertise", "chk_mentordomain_exp", _OPTIONAL_YEARS),
    (
        "mentorship_request",
        "chk_request_status",
        "request_status IN ('PENDING','ACCEPTED','REJECTED','CANCELLED')",
    ),
    (
        "mentorship_request",
        "chk_request_decision_metadata",
        "(request_status = 'PENDING' AND decision_at IS NULL AND decided_by_user_id IS NULL) "
        "OR (request_status <> 'PENDING' AND decision_at IS NOT NULL "
        "AND decided_by_user_id IS NOT NULL)",
    ),
    ("recommended_mentor", "chk_recmentor_rank", "rank_position > 0"),
    ("recommended_mentor", "chk_recmentor_score", "score >= 0"),
    ("mentor_allocation", "chk_allocation_status", "allocation_status IN ('ACTIVE','ENDED')"),
    (
        "mentor_allocation",
        "chk_allocation_end",
        "(allocation_status = 'ACTIVE' AND ended_at IS NULL) "
        "OR (allocation_status = 'ENDED' AND ended_at IS NOT NULL)",
    ),
    ("mentor_availability", "chk_slot_interval", "ends_at > starts_at"),
    (
        "mentor_availability",
        "chk_slot_status",
        "slot_status IN ('OPEN','BOOKED','BLOCKED','EXPIRED')",
    ),
    ("booking", "chk_booking_type", "booking_type IN ('MENTORSHIP','MOCK_INTERVIEW')"),
    ("booking", "chk_booking_status", "booking_status IN ('CONFIRMED','CANCELLED')"),
    (
        "booking",
        "chk_booking_cancellation",
        "(booking_status = 'CONFIRMED' AND cancelled_at IS NULL) "
        "OR (booking_status = 'CANCELLED' AND cancelled_at IS NOT NULL)",
    ),
    (
        "mentorship_session",
        "chk_session_status",
        "session_status IN ('SCHEDULED','COMPLETED','CANCELLED','NO_SHOW')",
    ),
    (
        "mentorship_session",
        "chk_session_times",
        "actual_end_at IS NULL OR actual_start_at IS NULL OR actual_end_at >= actual_start_at",
    ),
    (
        "session_feedback",
        "chk_comm_rating",
        "communication_rating IS NULL OR communication_rating BETWEEN 1 AND 5",
    ),
    (
        "session_feedback",
        "chk_help_rating",
        "helpfulness_rating IS NULL OR helpfulness_rating BETWEEN 1 AND 5",
    ),
    (
        "session_feedback",
        "chk_prep_rating",
        "technical_preparation_rating IS NULL OR technical_preparation_rating BETWEEN 1 AND 5",
    ),
    (
        "notification_outbox",
        "chk_outbox_status",
        "delivery_status IN ('PENDING','PROCESSING','SENT','FAILED')",
    ),
]

INDEXES = [
    ("user_account", "ix_user_role_status", "role_id, account_status"),
    ("mentor_profile", "ix_mentor_accepting_experience", "accepting_requests, years_experience"),
    ("student_skill", "ix_studentskill_skill", "skill_id, student_user_id"),
    ("mentor_skill", "ix_mentorskill_skill", "skill_id, mentor_user_id"),
    ("mentor_allocation", "ix_allocation_status", "allocation_status"),
    ("mentorship_session", "ix_session_status_start", "session_status, actual_start_at"),
    (
        "mentorship_request",
        "ix_request_student_status",
        "student_user_id, request_status, submitted_at",
    ),
    (
        "mentorship_request",
        "ix_request_mentor_status",
        "mentor_user_id, request_status, submitted_at",
    ),
    (
        "mentor_availability",
        "ix_availability_mentor_time",
        "mentor_user_id, starts_at, slot_status",
    ),
    ("booking", "ix_booking_allocation_status", "allocation_id, booking_status"),
    (
        "notification_outbox",
        "ix_outbox_delivery",
        "delivery_status, next_attempt_at, created_at",
    ),
    ("notification", "ix_notification_inbox", "recipient_user_id, read_at, created_at"),
    ("audit_log", "ix_audit_entity", "entity_type, entity_id, occurred_at"),
]

# table, generated column, type, expression, unique key, columns that must be unique, filter
GUARDS = [
    (
        "mentorship_request",
        "pending_request_key",
        "VARCHAR(100)",
        "CASE WHEN request_status = 'PENDING' "
        "THEN CONCAT(student_user_id, ':', mentor_user_id, ':', domain_id) ELSE NULL END",
        "uq_pending_request_guard",
        "student_user_id, mentor_user_id, domain_id",
        "request_status = 'PENDING'",
    ),
    (
        "booking",
        "active_availability_id",
        "BIGINT UNSIGNED",
        "CASE WHEN booking_status = 'CONFIRMED' THEN availability_id ELSE NULL END",
        "uq_booking_active_slot",
        "availability_id",
        "booking_status = 'CONFIRMED'",
    ),
]

# table, column, definition from the specification
COLUMNS = [
    ("audit_log", "audit_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("audit_log", "actor_user_id", "bigint unsigned NULL"),
    ("audit_log", "entity_id", "bigint unsigned NOT NULL"),
    ("audit_log", "occurred_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("booking", "booking_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("booking", "allocation_id", "bigint unsigned NOT NULL"),
    ("booking", "availability_id", "bigint unsigned NOT NULL"),
    ("booking", "booking_type", "varchar(30) NOT NULL DEFAULT 'MENTORSHIP'"),
    ("booking", "booking_status", "varchar(20) NOT NULL DEFAULT 'CONFIRMED'"),
    ("booking", "booked_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("booking", "cancelled_at", "datetime(6) NULL"),
    ("booking", "cancelled_by_user_id", "bigint unsigned NULL"),
    ("company", "company_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("department", "department_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentor_allocation", "allocation_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentor_allocation", "request_id", "bigint unsigned NOT NULL"),
    ("mentor_allocation", "allocation_status", "varchar(20) NOT NULL DEFAULT 'ACTIVE'"),
    ("mentor_allocation", "allocated_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("mentor_allocation", "ended_at", "datetime(6) NULL"),
    ("mentor_allocation", "ended_by_user_id", "bigint unsigned NULL"),
    ("mentor_availability", "availability_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentor_availability", "mentor_user_id", "bigint unsigned NOT NULL"),
    ("mentor_availability", "starts_at", "datetime(6) NOT NULL"),
    ("mentor_availability", "ends_at", "datetime(6) NOT NULL"),
    ("mentor_availability", "slot_status", "varchar(20) NOT NULL DEFAULT 'OPEN'"),
    ("mentor_availability", "created_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("mentor_domain_expertise", "mentor_user_id", "bigint unsigned NOT NULL"),
    ("mentor_domain_expertise", "domain_id", "bigint unsigned NOT NULL"),
    ("mentor_domain_expertise", "is_primary", "tinyint(1) NOT NULL DEFAULT '0'"),
    ("mentor_profile", "user_id", "bigint unsigned NOT NULL"),
    ("mentor_profile", "alumni_department_id", "bigint unsigned NOT NULL"),
    ("mentor_profile", "current_company_id", "bigint unsigned NULL"),
    ("mentor_profile", "years_experience", "decimal(4,1) NOT NULL DEFAULT '0.0'"),
    ("mentor_profile", "max_active_mentees", "smallint NOT NULL DEFAULT '1'"),
    ("mentor_profile", "accepting_requests", "tinyint(1) NOT NULL DEFAULT '1'"),
    ("mentor_review", "review_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentor_review", "session_id", "bigint unsigned NOT NULL"),
    ("mentor_review", "rating", "tinyint NOT NULL"),
    ("mentor_review", "submitted_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("mentor_skill", "mentor_user_id", "bigint unsigned NOT NULL"),
    ("mentor_skill", "skill_id", "bigint unsigned NOT NULL"),
    ("mentor_skill", "added_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("mentorship_domain", "domain_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentorship_request", "request_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentorship_request", "student_user_id", "bigint unsigned NOT NULL"),
    ("mentorship_request", "mentor_user_id", "bigint unsigned NOT NULL"),
    ("mentorship_request", "domain_id", "bigint unsigned NOT NULL"),
    ("mentorship_request", "request_status", "varchar(20) NOT NULL DEFAULT 'PENDING'"),
    ("mentorship_request", "submitted_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("mentorship_request", "decision_at", "datetime(6) NULL"),
    ("mentorship_request", "decided_by_user_id", "bigint unsigned NULL"),
    ("mentorship_session", "session_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("mentorship_session", "booking_id", "bigint unsigned NOT NULL"),
    ("mentorship_session", "session_status", "varchar(20) NOT NULL DEFAULT 'SCHEDULED'"),
    ("mentorship_session", "actual_start_at", "datetime(6) NULL"),
    ("mentorship_session", "actual_end_at", "datetime(6) NULL"),
    ("mentorship_session", "recorded_at", "datetime(6) NULL"),
    ("mentorship_session", "recorded_by_user_id", "bigint unsigned NULL"),
    ("notification", "notification_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("notification", "recipient_user_id", "bigint unsigned NOT NULL"),
    ("notification", "outbox_id", "bigint unsigned NOT NULL"),
    ("notification", "created_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("notification", "read_at", "datetime(6) NULL"),
    ("notification_outbox", "outbox_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("notification_outbox", "aggregate_id", "bigint unsigned NOT NULL"),
    ("notification_outbox", "delivery_status", "varchar(20) NOT NULL DEFAULT 'PENDING'"),
    ("notification_outbox", "attempt_count", "int NOT NULL DEFAULT '0'"),
    ("notification_outbox", "created_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("notification_outbox", "next_attempt_at", "datetime(6) NULL"),
    ("notification_outbox", "processed_at", "datetime(6) NULL"),
    ("recommendation_run", "run_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("recommendation_run", "student_user_id", "bigint unsigned NOT NULL"),
    ("recommendation_run", "executed_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("recommended_mentor", "recommendation_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("recommended_mentor", "run_id", "bigint unsigned NOT NULL"),
    ("recommended_mentor", "mentor_user_id", "bigint unsigned NOT NULL"),
    ("recommended_mentor", "created_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("role", "role_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("role", "is_active", "tinyint(1) NOT NULL DEFAULT '1'"),
    ("session_feedback", "feedback_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("session_feedback", "session_id", "bigint unsigned NOT NULL"),
    ("session_feedback", "submitted_by_user_id", "bigint unsigned NOT NULL"),
    ("session_feedback", "communication_rating", "tinyint NULL"),
    ("session_feedback", "helpfulness_rating", "tinyint NULL"),
    ("session_feedback", "technical_preparation_rating", "tinyint NULL"),
    ("session_feedback", "submitted_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("session_skill_assessment", "session_id", "bigint unsigned NOT NULL"),
    ("session_skill_assessment", "skill_id", "bigint unsigned NOT NULL"),
    ("skill", "skill_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("student_domain_interest", "student_user_id", "bigint unsigned NOT NULL"),
    ("student_domain_interest", "domain_id", "bigint unsigned NOT NULL"),
    ("student_profile", "user_id", "bigint unsigned NOT NULL"),
    ("student_profile", "department_id", "bigint unsigned NOT NULL"),
    ("student_skill", "student_user_id", "bigint unsigned NOT NULL"),
    ("student_skill", "skill_id", "bigint unsigned NOT NULL"),
    ("student_skill", "added_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    ("user_account", "user_id", "bigint unsigned NOT NULL AUTO_INCREMENT"),
    ("user_account", "role_id", "bigint unsigned NOT NULL"),
    ("user_account", "account_status", "varchar(20) NOT NULL DEFAULT 'ACTIVE'"),
    ("user_account", "created_at", "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)"),
    (
        "user_account",
        "updated_at",
        "datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)",
    ),
    ("user_account", "last_login_at", "datetime(6) NULL"),
]

# table, column, referenced table, referenced column, delete rule, name
FOREIGN_KEYS = [
    (
        "audit_log",
        "actor_user_id",
        "user_account",
        "user_id",
        " ON DELETE SET NULL",
        "fk_audit_actor",
    ),
    (
        "booking",
        "allocation_id",
        "mentor_allocation",
        "allocation_id",
        " ON DELETE RESTRICT",
        "fk_booking_allocation",
    ),
    (
        "booking",
        "availability_id",
        "mentor_availability",
        "availability_id",
        " ON DELETE RESTRICT",
        "fk_booking_availability",
    ),
    (
        "booking",
        "cancelled_by_user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_booking_canceller",
    ),
    (
        "mentor_allocation",
        "ended_by_user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_allocation_ender",
    ),
    (
        "mentor_allocation",
        "request_id",
        "mentorship_request",
        "request_id",
        " ON DELETE RESTRICT",
        "fk_allocation_request",
    ),
    (
        "mentor_availability",
        "mentor_user_id",
        "mentor_profile",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_availability_mentor",
    ),
    (
        "mentor_domain_expertise",
        "domain_id",
        "mentorship_domain",
        "domain_id",
        " ON DELETE RESTRICT",
        "fk_mentordomain_domain",
    ),
    (
        "mentor_domain_expertise",
        "mentor_user_id",
        "mentor_profile",
        "user_id",
        " ON DELETE CASCADE",
        "fk_mentordomain_mentor",
    ),
    (
        "mentor_profile",
        "alumni_department_id",
        "department",
        "department_id",
        " ON DELETE RESTRICT",
        "fk_mentor_department",
    ),
    (
        "mentor_profile",
        "current_company_id",
        "company",
        "company_id",
        " ON DELETE RESTRICT",
        "fk_mentor_company",
    ),
    (
        "mentor_profile",
        "user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_mentor_user",
    ),
    (
        "mentor_review",
        "session_id",
        "mentorship_session",
        "session_id",
        " ON DELETE RESTRICT",
        "fk_review_session",
    ),
    (
        "mentor_skill",
        "mentor_user_id",
        "mentor_profile",
        "user_id",
        " ON DELETE CASCADE",
        "fk_mentorskill_mentor",
    ),
    (
        "mentor_skill",
        "skill_id",
        "skill",
        "skill_id",
        " ON DELETE RESTRICT",
        "fk_mentorskill_skill",
    ),
    (
        "mentorship_request",
        "decided_by_user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_request_decider",
    ),
    (
        "mentorship_request",
        "domain_id",
        "mentorship_domain",
        "domain_id",
        " ON DELETE RESTRICT",
        "fk_request_domain",
    ),
    (
        "mentorship_request",
        "mentor_user_id",
        "mentor_profile",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_request_mentor",
    ),
    (
        "mentorship_request",
        "student_user_id",
        "student_profile",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_request_student",
    ),
    (
        "mentorship_session",
        "booking_id",
        "booking",
        "booking_id",
        " ON DELETE RESTRICT",
        "fk_session_booking",
    ),
    (
        "mentorship_session",
        "recorded_by_user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_session_recorder",
    ),
    (
        "notification",
        "outbox_id",
        "notification_outbox",
        "outbox_id",
        " ON DELETE RESTRICT",
        "fk_notification_outbox",
    ),
    (
        "notification",
        "recipient_user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_notification_user",
    ),
    (
        "recommendation_run",
        "student_user_id",
        "student_profile",
        "user_id",
        " ON DELETE CASCADE",
        "fk_recrun_student",
    ),
    (
        "recommended_mentor",
        "mentor_user_id",
        "mentor_profile",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_recmentor_mentor",
    ),
    (
        "recommended_mentor",
        "run_id",
        "recommendation_run",
        "run_id",
        " ON DELETE CASCADE",
        "fk_recmentor_run",
    ),
    (
        "session_feedback",
        "session_id",
        "mentorship_session",
        "session_id",
        " ON DELETE CASCADE",
        "fk_feedback_session",
    ),
    (
        "session_feedback",
        "submitted_by_user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_feedback_user",
    ),
    (
        "session_skill_assessment",
        "session_id",
        "mentorship_session",
        "session_id",
        " ON DELETE CASCADE",
        "fk_assess_session",
    ),
    (
        "session_skill_assessment",
        "skill_id",
        "skill",
        "skill_id",
        " ON DELETE RESTRICT",
        "fk_assess_skill",
    ),
    (
        "student_domain_interest",
        "domain_id",
        "mentorship_domain",
        "domain_id",
        " ON DELETE RESTRICT",
        "fk_studentdomain_domain",
    ),
    (
        "student_domain_interest",
        "student_user_id",
        "student_profile",
        "user_id",
        " ON DELETE CASCADE",
        "fk_studentdomain_student",
    ),
    (
        "student_profile",
        "department_id",
        "department",
        "department_id",
        " ON DELETE RESTRICT",
        "fk_student_department",
    ),
    (
        "student_profile",
        "user_id",
        "user_account",
        "user_id",
        " ON DELETE RESTRICT",
        "fk_student_user",
    ),
    (
        "student_skill",
        "skill_id",
        "skill",
        "skill_id",
        " ON DELETE RESTRICT",
        "fk_studentskill_skill",
    ),
    (
        "student_skill",
        "student_user_id",
        "student_profile",
        "user_id",
        " ON DELETE CASCADE",
        "fk_studentskill_student",
    ),
    ("user_account", "role_id", "role", "role_id", " ON DELETE RESTRICT", "fk_user_role"),
]


def _scalar(sql: str, **params):
    return op.get_bind().execute(sa.text(sql), params).scalar()


def _has_column(table: str, column: str) -> bool:
    return bool(
        _scalar(
            "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() "
            "AND table_name = :t AND column_name = :c",
            t=table,
            c=column,
        )
    )


def _has_index(table: str, name: str) -> bool:
    return bool(
        _scalar(
            "SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() "
            "AND table_name = :t AND index_name = :n",
            t=table,
            n=name,
        )
    )


def _has_check(table: str, name: str) -> bool:
    return bool(
        _scalar(
            "SELECT COUNT(*) FROM information_schema.table_constraints "
            "WHERE table_schema = DATABASE() AND table_name = :t AND constraint_name = :n "
            "AND constraint_type = 'CHECK'",
            t=table,
            n=name,
        )
    )


def _column_definition(table: str, column: str) -> str:
    """The live column written the same way as COLUMNS, so the two can be compared."""
    row = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT column_type, is_nullable, column_default, extra "
                "FROM information_schema.columns WHERE table_schema = DATABASE() "
                "AND table_name = :t AND column_name = :c"
            ),
            {"t": table, "c": column},
        )
        .one()
    )
    column_type, nullable, default, extra = row
    definition = column_type + (" NOT NULL" if nullable == "NO" else " NULL")
    if default is not None:
        definition += f" DEFAULT {default}" if "TIMESTAMP" in default else f" DEFAULT '{default}'"
    if "on update" in extra:
        definition += " ON UPDATE CURRENT_TIMESTAMP(6)"
    if "auto_increment" in extra:
        definition += " AUTO_INCREMENT"
    return definition


def _foreign_keys() -> dict[tuple[str, str], str]:
    rows = op.get_bind().execute(
        sa.text(
            "SELECT table_name, column_name, constraint_name "
            "FROM information_schema.key_column_usage "
            "WHERE table_schema = DATABASE() AND referenced_table_name IS NOT NULL"
        )
    )
    return {(table, column): name for table, column, name in rows}


def _align_columns() -> None:
    changes: dict[str, list[str]] = {}
    for table, column, definition in COLUMNS:
        if _column_definition(table, column) != definition:
            changes.setdefault(table, []).append(f"MODIFY COLUMN {column} {definition}")
    if changes:
        # A key and its references must change type together, so detach them first.
        for (table, _column), name in _foreign_keys().items():
            op.execute(f"ALTER TABLE {table} DROP FOREIGN KEY {name}")
        for table, clauses in changes.items():
            op.execute(f"ALTER TABLE {table} " + ", ".join(clauses))
    # Outside the branch above, so a re-run after an interruption restores every key.
    existing = _foreign_keys()
    for table, column, parent, parent_column, rule, name in FOREIGN_KEYS:
        if (table, column) not in existing:
            op.execute(
                f"ALTER TABLE {table} ADD CONSTRAINT {name} FOREIGN KEY ({column}) "
                f"REFERENCES {parent} ({parent_column}){rule}"
            )


# Earlier versions of scripts/seed_demo_data.py wrote a slot status that the specification does
# not have. A withdrawn slot is BLOCKED.
_LEGACY_SLOT = "slot_status = 'CANCELLED'"


def _preflight() -> None:
    """Report every row that would break a constraint before changing anything."""
    problems = []
    for table, name, expression in CHECKS:
        if not _has_check(table, name):
            allowed = f" AND NOT ({_LEGACY_SLOT})" if name == "chk_slot_status" else ""
            count = _scalar(
                f"SELECT COUNT(*) FROM {table} WHERE NOT ({expression}){allowed}"  # nosec B608
            )
            if count:
                problems.append(f"{table}: {count} row(s) violate {name} ({expression})")
    for table, _column, _type, _expr, key, columns, condition in GUARDS:
        if not _has_index(table, key):
            count = _scalar(
                f"SELECT COUNT(*) FROM (SELECT 1 FROM {table} WHERE {condition} "  # nosec B608
                f"GROUP BY {columns} HAVING COUNT(*) > 1) duplicates"
            )
            if count:
                problems.append(f"{table}: {count} duplicate group(s) violate {key} ({columns})")
    if problems:
        raise RuntimeError(
            "Existing data violates the new constraints. Nothing was changed. "
            "Correct these rows, then run the migration again:\n  - " + "\n  - ".join(problems)
        )


def upgrade() -> None:
    _preflight()
    op.execute(
        f"UPDATE mentor_availability SET slot_status = 'BLOCKED' WHERE {_LEGACY_SLOT}"  # nosec B608
    )

    _align_columns()

    for table, column, column_type, expression, key, _columns, _condition in GUARDS:
        if not _has_column(table, column):
            op.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} {column_type} "
                f"GENERATED ALWAYS AS ({expression}) STORED"
            )
        if not _has_index(table, key):
            op.execute(f"ALTER TABLE {table} ADD UNIQUE KEY {key} ({column})")

    for table, name, expression in CHECKS:
        if not _has_check(table, name):
            op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK ({expression})")

    for table, name, columns in INDEXES:
        if not _has_index(table, name):
            op.execute(f"CREATE INDEX {name} ON {table} ({columns})")


def downgrade() -> None:
    raise NotImplementedError(
        "Removing integrity guards would allow double bookings. Fix forward instead."
    )
