# Companion verification

Run only after verifying `SELECT DATABASE()` returns `alumniconnect_test`. The table names and columns below match `backend/app/db/schema.sql`.

```sql
SELECT DATABASE();
SELECT request_id, COUNT(*) AS allocation_count
FROM mentor_allocation GROUP BY request_id HAVING COUNT(*) > 1;
SELECT availability_id, COUNT(*) AS confirmed_booking_count
FROM booking WHERE booking_status='CONFIRMED' GROUP BY availability_id HAVING COUNT(*) > 1;
SELECT v1.mentor_user_id, v1.availability_id, v2.availability_id
FROM mentor_availability v1
JOIN mentor_availability v2 ON v1.mentor_user_id=v2.mentor_user_id AND v1.availability_id<v2.availability_id
WHERE v1.slot_status='OPEN' AND v2.slot_status='OPEN'
  AND v1.starts_at < v2.ends_at AND v2.starts_at < v1.ends_at;
SELECT booking_id, COUNT(*) AS session_count
FROM mentorship_session GROUP BY booking_id HAVING COUNT(*) > 1;
SELECT session_id, COUNT(*) AS review_count
FROM mentor_review GROUP BY session_id HAVING COUNT(*) > 1;
SELECT session_id, submitted_by_user_id, COUNT(*) AS feedback_count
FROM session_feedback GROUP BY session_id, submitted_by_user_id HAVING COUNT(*) > 1;
SELECT r.student_user_id, r.mentor_user_id, COUNT(*) AS active_allocations
FROM mentor_allocation a JOIN mentorship_request r ON r.request_id=a.request_id
WHERE a.allocation_status='ACTIVE'
GROUP BY r.student_user_id, r.mentor_user_id HAVING COUNT(*) > 1;
SELECT event_type, delivery_status, COUNT(*) AS event_count
FROM notification_outbox GROUP BY event_type, delivery_status;
SELECT outbox_id, recipient_user_id, COUNT(*) AS deliveries
FROM notification GROUP BY outbox_id, recipient_user_id HAVING COUNT(*) > 1;
```

These are read-only duplicate/state checks. Interval overlap races, rollback injection, Redis TTL/invalidation, Neo4j projection, worker crash/replay, browser UX, and performance percentiles still require their linked procedures. Sequential Bruno runs cannot certify those cases.
