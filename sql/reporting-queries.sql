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