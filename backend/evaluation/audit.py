"""Check cross-table invariants in addition to enforced SQL constraints."""
from django.db import connection

CHECKS = {
    'over_capacity': """SELECT count(*) FROM scheduling_session s WHERE
      (SELECT count(*) FROM bookings_booking b WHERE b.session_id=s.id AND b.status='confirmed') > s.capacity""",
    'room_capacity': """SELECT count(*) FROM scheduling_session s JOIN scheduling_room r ON r.id=s.room_id
      JOIN scheduling_service v ON v.id=s.service_id WHERE s.capacity>r.capacity OR (v.kind='personal' AND s.capacity<>1)""",
    'duplicate_active': """SELECT count(*) FROM (SELECT member_id,session_id FROM bookings_booking
      WHERE status='confirmed' GROUP BY member_id,session_id HAVING count(*)>1) x""",
    'cancelled_session_active_booking': """SELECT count(*) FROM bookings_booking b JOIN scheduling_session s
      ON s.id=b.session_id WHERE b.status='confirmed' AND s.status='cancelled'""",
    'member_overlap': """SELECT count(*) FROM bookings_booking b JOIN bookings_booking c
      ON b.member_id=c.member_id AND b.id<c.id JOIN scheduling_session s ON s.id=b.session_id
      JOIN scheduling_session t ON t.id=c.session_id WHERE b.status='confirmed' AND c.status='confirmed'
      AND s.status='published' AND t.status='published' AND s.starts_at<t.ends_at AND t.starts_at<s.ends_at""",
    'uncovered_membership': """SELECT count(*) FROM bookings_booking b JOIN scheduling_session s ON s.id=b.session_id
      WHERE b.status='confirmed' AND NOT EXISTS (SELECT 1 FROM memberships_membership m
      JOIN memberships_planservice p ON p.plan_id=m.plan_id WHERE m.member_id=b.member_id
      AND m.status='active' AND m.starts_at<=s.starts_at AND m.ends_at>=s.ends_at AND p.service_id=s.service_id)""",
    'unqualified_trainer': """SELECT count(*) FROM scheduling_session s WHERE NOT EXISTS
      (SELECT 1 FROM scheduling_trainerqualification q WHERE q.trainer_id=s.trainer_id
      AND q.service_id=s.service_id AND q.is_active)""",
    'unavailable_trainer': """SELECT count(*) FROM scheduling_session s WHERE NOT EXISTS
      (SELECT 1 FROM scheduling_traineravailability a WHERE a.trainer_id=s.trainer_id AND a.is_active
      AND a.starts_at<=s.starts_at AND a.ends_at>=s.ends_at)""",
    'trainer_overlap': """SELECT count(*) FROM scheduling_session s JOIN scheduling_session t
      ON s.id<t.id AND s.trainer_id=t.trainer_id WHERE s.status='published' AND t.status='published'
      AND s.starts_at<t.ends_at AND t.starts_at<s.ends_at""",
    'room_overlap': """SELECT count(*) FROM scheduling_session s JOIN scheduling_session t
      ON s.id<t.id AND s.room_id=t.room_id WHERE s.status='published' AND t.status='published'
      AND s.starts_at<t.ends_at AND t.starts_at<s.ends_at""",
    'invalid_attendance': """SELECT count(*) FROM attendance_attendance a JOIN bookings_booking b ON b.id=a.booking_id
      JOIN scheduling_session s ON s.id=b.session_id WHERE b.status<>'confirmed' OR s.status<>'published'
      OR a.operated_at<s.starts_at OR (a.operator_id<>s.trainer_id AND NOT EXISTS
      (SELECT 1 FROM accounts_user u WHERE u.id=a.operator_id AND (u.role='admin' OR u.is_staff)))""",
    'invalid_booking_time': """SELECT count(*) FROM bookings_booking b JOIN scheduling_session s ON s.id=b.session_id
      WHERE b.created_at>=s.starts_at OR (b.cancelled_at IS NOT NULL AND
      (b.cancelled_at<b.created_at OR b.cancelled_at>=s.starts_at))""",
}


def audit():
    with connection.cursor() as cursor:
        result = {}
        for name, sql in CHECKS.items():
            cursor.execute(sql)
            result[name] = cursor.fetchone()[0]
    return result
