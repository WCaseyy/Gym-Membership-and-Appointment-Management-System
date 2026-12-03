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

DRF 会话认证的未登录响应为 403，不应把所有 403 都当成密码错误。

## 会员改期

POST `/api/bookings/{id}/reschedule/` 接受与新预约相同的 session_id。首次成功返回 201，重试同一目标返回 200。记录中的 previous 指向上一步预约，cancel_reason 标明取消来源。详细错误行为及事务边界见 [组员 A 设计与交付](组员A设计与交付.md)。

## B：会员资格扩展

GET `/memberships/?page=1` 返回本人资格和套餐服务，禁止会员写入；管理操作通过 Django Admin 完成。资格校验已接入新预约，取消规则保持原样。字段、错误码、时间边界、事务协议及改期接入示例见 [B 模块交接](member-b-handoff.md)。

## 管理员运营报表

管理员从侧栏进入“运营报表”。课程、教练和出勤按场次开始日期筛选。场地按与日期窗口重叠的时间筛选。每天使用上海时区，开始日期和结束日期均包含在内。

| GET 接口（前缀 /api/reports/） | 返回内容 |
| --- | --- |
| options/ | 课程和教练筛选选项 |
| sessions/ | 有效预约、取消、满座率和取消率 |
| trainers/ | 各教练的非取消场次数与计划课时 |
| attendance/ | 已签到、缺席、未登记人数和已登记者的出勤率 |
| rooms/ | 各场地的排课时长、营业时长和使用率 |

四个数据接口支持 date_from、date_to（YYYY-MM-DD）、service_id 和 trainer_id。场地接口要求起止日期。单个场次跨越查询边界时，场地排课只计窗口内的时长。使用率按营业时段内排课时长除以营业时长计算；课程和教练筛选只影响分子。

在管理后台的“场地每日营业时间”中可设置每日开放和关闭时间。当前支持每天相同、当天结束的营业时段。A、B、C 三个演示场馆设为 08:00–21:00。未配置时仍返回排课时长，营业时长和使用率返回 null。出勤率没有已登记样本时同样返回 null。

课程统计和出勤统计采用服务端分页。page 从 1 开始，page_size 默认 20，最大 100。响应包含 count、page、pages、page_size 和当前页 results，按开始时间、场次编号排序。页码超过末页时返回末页，空结果返回第 1 页。课程响应的 summary 包含整个筛选范围内已发布场次数 published_count、有效预约 confirmed_count 和总名额 capacity。总名额使用率为有效预约除以总名额，分母为零时显示“—”。


### 场地统计实现对照

在本机独立 PostgreSQL 测试库中生成 5,000 个一小时场次，从当地 12:30 起逐小时排入，包含跨午夜场次和取消场次；另设一个未配置营业时间的空场地。对场次表执行 ANALYZE 后，用相同日期比较接口的统计逻辑与 reporting-queries.sql 第 6 条查询，核对场地、排课时长、营业时长和使用率。每个窗口先预热一次，再取三次中位数，以下时间仅涵盖统计与读取结果。

| 日期窗口 | 现有实现 | 按场地和日期展开的 SQL |
| --- | ---: | ---: |
| 1 天 | 5.0 ms | 1.7 ms |
| 8 天 | 10.5 ms | 4.6 ms |
| 365 天 | 151.0 ms | 775.7 ms |

三个窗口的结果一致。按天展开的 SQL 在短窗口更快，但全年查询在该数据集上的开销更大，因此在线报表继续使用现有实现，SQL 用作独立复核。
