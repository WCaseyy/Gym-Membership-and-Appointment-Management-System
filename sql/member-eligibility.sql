-- 参数由数据库驱动绑定，禁止拼接用户输入。
-- 目标课程资格，参数依次为 member_id、class_start、class_end、service_id。
SELECT m.id, m.plan_id, m.starts_at, m.ends_at
FROM memberships_membership AS m
JOIN memberships_planservice AS ps ON ps.plan_id = m.plan_id
WHERE m.member_id = %s AND m.status = 'active'
  AND m.starts_at <= %s AND m.ends_at >= %s
  AND ps.service_id = %s
ORDER BY m.ends_at, m.id LIMIT 1;

-- 查看现在有效资格：active 只是未撤销，必须同时判断时间。
SELECT m.id, p.name, m.starts_at, m.ends_at
FROM memberships_membership AS m
JOIN memberships_membershipplan AS p ON p.id = m.plan_id
WHERE m.member_id = %s AND m.status = 'active'
  AND m.starts_at <= CURRENT_TIMESTAMP AND m.ends_at > CURRENT_TIMESTAMP;
