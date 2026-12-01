# 第一版 API 约定

基础路径 `/api`，JSON 响应。开发时从 `http://127.0.0.1:5173/api/` 访问，经 Vite 代理。列表页大小 24。

## 会话与 CSRF

先 GET `/auth/csrf/`，把 csrfToken 放进后续写请求的 `X-CSRFToken` 请求头。浏览器保存 Cookie。登录成功会旋转 token，使用登录响应中的新 token。凭证为 HttpOnly 会话 Cookie，不保存到 localStorage。

| 方法 | 路径 | 输入／筛选 | 返回 |
| --- | --- | --- | --- |
| GET | /auth/csrf/ | 无需登录 | `{csrfToken}` |
| POST | /auth/login/ | `{username, password}` + CSRF | `{user, csrfToken}` |
| GET | /auth/me/ | 已登录 | 当前用户 |
| POST | /auth/logout/ | 已登录 + CSRF | `{message}` |
| GET | /services/ | page | 服务列表 |
| GET | /sessions/ | kind=group/personal、date=YYYY-MM-DD、page | 未来已发布场次，包含满员 |
| GET | /bookings/ | status=confirmed/cancelled、page | 本人预约 |
| POST | /bookings/ | `{session_id}` | 新建 201，重复有效预约 200 |
| POST | /bookings/{id}/cancel/ | 无请求体 | 200，返回取消结果 |

除登录和 CSRF 接口外均需登录；写请求均需 CSRF。所有者由服务端会话决定，不接受客户端指定 member_id。

## 响应示例

```json
{
  "count": 28,
  "next": "http://127.0.0.1:5173/api/sessions/?page=2",
  "previous": null,
  "results": [{
    "id": 1,
    "service": {"id": 1, "name": "舒展瑜伽", "kind": "group", "description": "课程介绍", "level": "入门友好"},
    "trainer_name": "林教练", "room_name": "A 馆 · 团课空间",
    "starts_at": "2026-09-29T09:00:00+08:00", "ends_at": "2026-09-29T10:00:00+08:00",
    "capacity": 12, "confirmed_count": 0, "remaining": 12,
    "status": "published", "my_booking_id": null
  }]
}
```

预约包含 id、status、created_at、cancelled_at，以及上述结构的 session。日期和数值仅为示例。列表剩余名额是读取快照，提交预约时后端重新检查。

错误结构：

```json
{"error": {"code": "session_full", "message": "这节课已经满员，请选择其他场次。", "fields": {"detail": "这节课已经满员，请选择其他场次。"}}}
```

fields 可选，输入错误时包含字段信息。显示 message，逻辑判断 code。

| 状态 | code 示例 | 含义 |
| --- | --- | --- |
| 400 | validation_error、invalid_credentials | 参数／登录错误 |
| 403 | not_authenticated、member_required、csrf_failed、permission_denied | 未登录／角色／CSRF 校验失败 |
| 404 | session_not_found、booking_not_found | 不存在或不属于本人 |
| 409 | session_full、session_unavailable、member_time_conflict、cancellation_closed | 业务条件不满足 |
| 429 | throttled | 登录请求过于频繁 |

DRF 会话认证的未登录响应为 403，不应把所有 403 都当成密码错误。改期、签到和资格接口尚未加入。

## 会员改期

POST `/api/bookings/{id}/reschedule/` 接受与新预约相同的 session_id。首次成功返回 201，重试同一目标返回 200。记录中的 previous 指向上一步预约，cancel_reason 标明取消来源。详细错误行为及事务边界见 [组员 A 设计与交付](组员A设计与交付.md)。
