-- Read-only examples. Use the demo database.

-- Member history with service, trainer and room.
SELECT b.id, member.username AS member, svc.name AS service,
       coach.display_name AS trainer, room.name AS room, s.starts_at, b.status
FROM bookings_booking b
JOIN accounts_user member ON member.id = b.member_id
JOIN scheduling_session s ON s.id = b.session_id
JOIN scheduling_service svc ON svc.id = s.service_id
JOIN accounts_user coach ON coach.id = s.trainer_id
JOIN scheduling_room room ON room.id = s.room_id
ORDER BY b.created_at DESC;

-- Seat counts, including sessions with no bookings.
SELECT s.id, svc.name, s.starts_at, s.capacity,
       COUNT(b.id) FILTER (WHERE b.status = 'confirmed') AS confirmed,
       s.capacity - COUNT(b.id) FILTER (WHERE b.status = 'confirmed') AS remaining
FROM scheduling_session s
JOIN scheduling_service svc ON svc.id = s.service_id
LEFT JOIN bookings_booking b ON b.session_id = s.id
WHERE s.status = 'published' AND s.starts_at > NOW()
GROUP BY s.id, svc.name
ORDER BY s.starts_at;

-- Planned instructor hours, not attendance or completed hours.
-- Joining bookings here would incorrectly multiply group teaching hours.
SELECT coach.display_name, COUNT(s.id) AS sessions,
       SUM(EXTRACT(EPOCH FROM (s.ends_at - s.starts_at)) / 3600.0) AS planned_hours
FROM scheduling_session s
JOIN accounts_user coach ON coach.id = s.trainer_id
WHERE s.status = 'published' AND s.starts_at >= NOW()
GROUP BY coach.id, coach.display_name
ORDER BY planned_hours DESC;
