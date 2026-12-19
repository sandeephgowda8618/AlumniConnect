-- AlumniConnect Database Triggers (MySQL 8.x / InnoDB)
-- Aligned with AlumniConnect SQL Query Catalogue Final (TR01–TR04) & Relational Design

DELIMITER $$

-- ============================================================================
-- TR01: Audit Request Status Changes
-- Writes an immutable audit_log record whenever request_status transitions.
-- Uses @app_actor_user_id session variable when set by the application connection.
-- ============================================================================
DROP TRIGGER IF EXISTS trg_request_status_audit$$
CREATE TRIGGER trg_request_status_audit
AFTER UPDATE ON mentorship_request
FOR EACH ROW
BEGIN
    IF NOT (OLD.request_status <=> NEW.request_status) THEN
        INSERT INTO audit_log
            (entity_type, entity_id, action, actor_user_id,
             old_values_json, new_values_json, occurred_at)
        VALUES
            ('MENTORSHIP_REQUEST', OLD.request_id, 'STATUS_CHANGED',
             COALESCE(NEW.decided_by_user_id, @app_actor_user_id),
             JSON_OBJECT('request_status', OLD.request_status),
             JSON_OBJECT('request_status', NEW.request_status, 'decision_reason', NEW.decision_reason),
             CURRENT_TIMESTAMP(6));
    END IF;
END$$


-- ============================================================================
-- TR02: Reject Invalid Request-Status Transitions
-- Lifecycle invariant: PENDING -> ACCEPTED, REJECTED, or CANCELLED.
-- Terminal states cannot be altered.
-- ============================================================================
DROP TRIGGER IF EXISTS trg_request_status_guard$$
CREATE TRIGGER trg_request_status_guard
BEFORE UPDATE ON mentorship_request
FOR EACH ROW
BEGIN
    IF OLD.request_status <> NEW.request_status THEN
        IF OLD.request_status <> 'PENDING'
           OR NEW.request_status NOT IN ('ACCEPTED', 'REJECTED', 'CANCELLED') THEN
            SIGNAL SQLSTATE '45000'
              SET MESSAGE_TEXT = 'Invalid mentorship request status transition: Terminal states cannot be transitioned';
        END IF;
    END IF;
END$$


-- ============================================================================
-- TR03: Validate Session Status Transitions
-- Lifecycle invariant: SCHEDULED -> COMPLETED, CANCELLED, or NO_SHOW.
-- Terminal states cannot be altered.
-- ============================================================================
DROP TRIGGER IF EXISTS trg_session_status_guard$$
CREATE TRIGGER trg_session_status_guard
BEFORE UPDATE ON mentorship_session
FOR EACH ROW
BEGIN
    IF OLD.session_status <> NEW.session_status THEN
        IF OLD.session_status <> 'SCHEDULED'
           OR NEW.session_status NOT IN ('COMPLETED', 'CANCELLED', 'NO_SHOW') THEN
            SIGNAL SQLSTATE '45000'
              SET MESSAGE_TEXT = 'Invalid mentorship session status transition: Terminal states cannot be transitioned';
        END IF;
    END IF;
END$$


-- ============================================================================
-- TR04: Guard Mentor Review Integrity
-- Enforces that a review can only be inserted for a COMPLETED session.
-- ============================================================================
DROP TRIGGER IF EXISTS trg_mentor_review_validate$$
CREATE TRIGGER trg_mentor_review_validate
BEFORE INSERT ON mentor_review
FOR EACH ROW
BEGIN
    DECLARE v_session_status VARCHAR(20);

    SELECT session_status
      INTO v_session_status
    FROM mentorship_session
    WHERE session_id = NEW.session_id;

    IF v_session_status IS NULL THEN
        SIGNAL SQLSTATE '45000'
          SET MESSAGE_TEXT = 'Referenced mentorship session does not exist';
    END IF;

    IF v_session_status <> 'COMPLETED' THEN
        SIGNAL SQLSTATE '45000'
          SET MESSAGE_TEXT = 'Review must reference a COMPLETED session';
    END IF;
END$$

-- Guards from Relational Design Specification 10.5 and 10.6
DROP TRIGGER IF EXISTS trg_feedback_participant_guard$$
CREATE TRIGGER trg_feedback_participant_guard
BEFORE INSERT ON session_feedback
FOR EACH ROW
BEGIN
  DECLARE v_student BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_mentor BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_status VARCHAR(20) DEFAULT NULL;
 
  SELECT mr.student_user_id, mr.mentor_user_id, ms.session_status
    INTO v_student, v_mentor, v_status
  FROM mentorship_session ms
  JOIN booking b ON b.booking_id = ms.booking_id
  JOIN mentor_allocation ma ON ma.allocation_id = b.allocation_id
  JOIN mentorship_request mr ON mr.request_id = ma.request_id
  WHERE ms.session_id = NEW.session_id;
 
  IF v_status IS NULL OR v_status <> 'COMPLETED' THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Feedback requires a completed session';
  END IF;
 
  IF NEW.submitted_by_user_id NOT IN (v_student, v_mentor) THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Only a session participant may submit feedback';
  END IF;
END$$

DROP TRIGGER IF EXISTS trg_allocation_status_guard$$
CREATE TRIGGER trg_allocation_status_guard
BEFORE UPDATE ON mentor_allocation
FOR EACH ROW
BEGIN
  IF OLD.allocation_status <> NEW.allocation_status THEN
    IF OLD.allocation_status <> 'ACTIVE' OR NEW.allocation_status <> 'ENDED' THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Allocation can transition only from ACTIVE to ENDED';
    END IF;
  END IF;
END$$

DROP TRIGGER IF EXISTS trg_booking_status_guard$$
CREATE TRIGGER trg_booking_status_guard
BEFORE UPDATE ON booking
FOR EACH ROW
BEGIN
  IF OLD.booking_status <> NEW.booking_status THEN
    IF OLD.booking_status <> 'CONFIRMED' OR NEW.booking_status <> 'CANCELLED' THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Booking can transition only from CONFIRMED to CANCELLED';
    END IF;
  END IF;
  IF NEW.booking_status = 'CANCELLED' AND NEW.cancelled_at IS NULL THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Cancelled booking requires cancelled_at';
  END IF;
END$$

DELIMITER ;

