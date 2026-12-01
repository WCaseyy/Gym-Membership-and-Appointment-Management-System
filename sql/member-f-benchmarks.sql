-- Two E-derived core read queries are parameterized and executed by
-- backend/scheduling/management/commands/benchmark_evaluation.py.
-- Existing indexes and correctness constraints are NEVER removed.
-- The candidate indexes below are experiment-only and rolled back afterwards.
-- Q1: E query 1, session LEFT JOIN booking status aggregation in a 7-day window.
-- Q2: E query 4, NOT EXISTS booking history in the same 7-day window.
-- These are SQL-core experiments, not end-to-end report endpoint timings.
CREATE INDEX f_eval_session_start_idx ON scheduling_session (starts_at, id);
CREATE INDEX f_eval_booking_status_idx ON bookings_booking (session_id, status);
