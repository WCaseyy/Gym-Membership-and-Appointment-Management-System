-- ============================================================================
-- 原力健身管理系统 · 统计查询与视图脚本 (PostgreSQL)
-- 说明：包含课程预约统计、教练工作量统计、场次预约/取消明细统计、
--       NOT EXISTS 查询及视图（严格对齐当前数据库表结构）
-- ============================================================================

-- 1. 课程场次预约与满座/取消率统计（保留无人预约场次，防止除零）
SELECT
    s.id AS session_id,
    s.starts_at,
    srv.name AS service_name,
    COALESCE(u.display_name, u.username) AS trainer_name,
    r.name AS room_name,
    COALESCE(s.capacity, 0) AS capacity,
    COUNT(b.id) FILTER (WHERE b.status = 'confirmed') AS expected_count,
    COUNT(b.id) FILTER (WHERE b.status = 'cancelled') AS cancelled_count,
    CASE
        WHEN s.status = 'cancelled' OR COALESCE(s.capacity, 0) = 0 THEN NULL
        ELSE ROUND(
            (COUNT(b.id) FILTER (WHERE b.status = 'confirmed'))::numeric
            / s.capacity::numeric,
            4
        )
    END AS fill_rate,
    CASE
        WHEN (
            COUNT(b.id) FILTER (WHERE b.status = 'confirmed')
            + COUNT(b.id) FILTER (WHERE b.status = 'cancelled')
        ) = 0 THEN NULL
        ELSE ROUND(
            (COUNT(b.id) FILTER (WHERE b.status = 'cancelled'))::numeric
            / (
                COUNT(b.id) FILTER (WHERE b.status = 'confirmed')
                + COUNT(b.id) FILTER (WHERE b.status = 'cancelled')
            )::numeric,
            4
        )
    END AS cancel_rate,
    s.status
FROM scheduling_session s
LEFT JOIN scheduling_service srv ON srv.id = s.service_id
LEFT JOIN accounts_user u ON u.id = s.trainer_id
LEFT JOIN scheduling_room r ON r.id = s.room_id
LEFT JOIN bookings_booking b ON b.session_id = s.id
GROUP BY
    s.id,
    s.starts_at,
    srv.name,
    u.display_name,
    u.username,
    r.name,
    s.capacity,
    s.status
ORDER BY s.starts_at, s.id;


-- 2. 教练排课场次与计划课时统计（按非取消场次聚合，避免团课人数倍增时长）
SELECT
    u.id AS trainer_id,
    COALESCE(u.display_name, u.username) AS trainer_name,
    COUNT(s.id) FILTER (WHERE s.status <> 'cancelled') AS session_count,
    ROUND(
        COALESCE(
            SUM(
                CASE
                    WHEN s.status <> 'cancelled'
                     AND s.starts_at IS NOT NULL
                     AND s.ends_at IS NOT NULL
                     AND s.ends_at > s.starts_at
                    THEN EXTRACT(EPOCH FROM (s.ends_at - s.starts_at)) / 3600.0
                    ELSE 0
                END
            ),
            0
        )::numeric,
        2
    ) AS planned_hours
FROM accounts_user u
LEFT JOIN scheduling_session s ON s.trainer_id = u.id
WHERE u.role = 'trainer'
GROUP BY u.id, u.display_name, u.username
ORDER BY planned_hours DESC, u.id ASC;


-- 3. 场次预约状态与取消率汇总（多表连接 + 条件聚合 + 防除零）
SELECT
    s.id AS session_id,
    s.starts_at,
    srv.name AS service_name,
    COUNT(b.id) FILTER (WHERE b.status = 'confirmed') AS confirmed_count,
    COUNT(b.id) FILTER (WHERE b.status = 'cancelled') AS cancelled_count,
    COUNT(b.id) AS total_booking_rows,
    CASE
        WHEN COUNT(b.id) = 0 THEN NULL
        ELSE ROUND(
            (COUNT(b.id) FILTER (WHERE b.status = 'cancelled'))::numeric
            / COUNT(b.id)::numeric,
            4
        )
    END AS booking_cancel_ratio
FROM scheduling_session s
LEFT JOIN scheduling_service srv ON srv.id = s.service_id
LEFT JOIN bookings_booking b ON b.session_id = s.id
GROUP BY s.id, s.starts_at, srv.name
ORDER BY s.starts_at, s.id;


-- 4. NOT EXISTS 示例：查询没有任何预约记录的课程场次
SELECT
    s.id AS session_id,
    s.starts_at,
    srv.name AS service_name,
    s.status
FROM scheduling_session s
LEFT JOIN scheduling_service srv ON srv.id = s.service_id
WHERE NOT EXISTS (
    SELECT 1
    FROM bookings_booking b
    WHERE b.session_id = s.id
)
ORDER BY s.starts_at, s.id;


-- 5. 视图定义：课程统计视图（方便后续直接 SELECT 查询）
CREATE OR REPLACE VIEW v_session_report AS
SELECT
    s.id AS session_id,
    s.starts_at,
    srv.name AS service_name,
    COALESCE(u.display_name, u.username) AS trainer_name,
    r.name AS room_name,
    COALESCE(s.capacity, 0) AS capacity,
    COUNT(b.id) FILTER (WHERE b.status = 'confirmed') AS expected_count,
    COUNT(b.id) FILTER (WHERE b.status = 'cancelled') AS cancelled_count,
    CASE
        WHEN s.status = 'cancelled' OR COALESCE(s.capacity, 0) = 0 THEN NULL
        ELSE ROUND(
            (COUNT(b.id) FILTER (WHERE b.status = 'confirmed'))::numeric
            / s.capacity::numeric,
            4
        )
    END AS fill_rate,
    CASE
        WHEN (
            COUNT(b.id) FILTER (WHERE b.status = 'confirmed')
            + COUNT(b.id) FILTER (WHERE b.status = 'cancelled')
        ) = 0 THEN NULL
        ELSE ROUND(
            (COUNT(b.id) FILTER (WHERE b.status = 'cancelled'))::numeric
            / (
                COUNT(b.id) FILTER (WHERE b.status = 'confirmed')
                + COUNT(b.id) FILTER (WHERE b.status = 'cancelled')
            )::numeric,
            4
        )
    END AS cancel_rate,
    s.status
FROM scheduling_session s
LEFT JOIN scheduling_service srv ON srv.id = s.service_id
LEFT JOIN accounts_user u ON u.id = s.trainer_id
LEFT JOIN scheduling_room r ON r.id = s.room_id
LEFT JOIN bookings_booking b ON b.session_id = s.id
GROUP BY
    s.id,
    s.starts_at,
    srv.name,
    u.display_name,
    u.username,
    r.name,
    s.capacity,
    s.status;
-- 6. 场地使用率复核。两端日期均包含，营业时间按上海当地时间计算。
-- 先按天截取场次，再按营业时段截取；每天的分母只计算一次。
WITH params AS (
    SELECT (now() AT TIME ZONE 'Asia/Shanghai')::date AS first_day,
           (now() AT TIME ZONE 'Asia/Shanghai')::date + 7 AS last_day
), room_days AS (
    SELECT r.id, r.name, p.first_day + n AS day, h.opens_at, h.closes_at
    FROM scheduling_room r
    LEFT JOIN scheduling_roomhours h ON h.room_id = r.id
    CROSS JOIN params p
    CROSS JOIN LATERAL generate_series(0, p.last_day - p.first_day) n
), windows AS (
    SELECT *, day::timestamp AT TIME ZONE 'Asia/Shanghai' AS day_start,
           (day + 1)::timestamp AT TIME ZONE 'Asia/Shanghai' AS day_end,
           (day + opens_at) AT TIME ZONE 'Asia/Shanghai' AS open_start,
           (day + closes_at) AT TIME ZONE 'Asia/Shanghai' AS open_end
    FROM room_days
), daily AS (
    SELECT w.*, COALESCE(u.scheduled, 0) AS scheduled, COALESCE(u.in_hours, 0) AS in_hours
    FROM windows w
    CROSS JOIN LATERAL (
        SELECT SUM(EXTRACT(epoch FROM least(s.ends_at, w.day_end) -
                                      greatest(s.starts_at, w.day_start))) AS scheduled,
               SUM(greatest(0, EXTRACT(epoch FROM least(s.ends_at, w.open_end) -
                                                  greatest(s.starts_at, w.open_start))))
                   FILTER (WHERE w.open_start IS NOT NULL) AS in_hours
        FROM scheduling_session s
        WHERE s.room_id = w.id AND s.status = 'published'
          AND s.starts_at < w.day_end AND s.ends_at > w.day_start
    ) u
)
SELECT id, name, round(sum(scheduled) / 3600, 2) AS scheduled_hours,
       round(sum(EXTRACT(epoch FROM open_end - open_start)) / 3600, 2) AS available_hours,
       round(sum(in_hours) / nullif(sum(EXTRACT(epoch FROM open_end - open_start)), 0), 4) AS utilization
FROM daily GROUP BY id, name ORDER BY name;
