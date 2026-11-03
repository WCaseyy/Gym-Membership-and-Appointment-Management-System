# 出勤模块数据库与接口设计（成员 D）

> 模块职责：补齐预约后的实际服务流程，记录会员是否到课，为统计分析提供真实、可追溯的出勤数据。

## 数据模型

`attendance.Attendance` —— 一条有效预约最多一条出勤记录：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| booking | OneToOne → bookings.Booking | **UNIQUE**，PROTECT | 数据库层防止重复登记 |
| status | VARCHAR(10) | CHECK IN ('attended','absent') | 已出勤 / 缺席 |
| operator | FK → accounts.User | PROTECT | 登记人（该场次教练或管理员） |
| operated_at | TIMESTAMPTZ | auto now | 登记时间 |
| corrected_by / corrected_at | FK / TIMESTAMPTZ | 可空 | 更正记录（更正人与时间） |

关键设计决策：

1. **不冗余存 session_id**：出勤→场次经 `attendance.booking.session` 推导，满足 3NF；
2. **“未登记”不是一条记录**：缺席 = `status='absent'` 的记录；未登记 = 无记录（`unrecorded` 仅为展示概念）；
3. **防重复登记是数据库级的**：OneToOne UNIQUE + 服务层幂等（重复提交返回已有记录，200）；
4. **取消不可登记**：已取消预约 / 已取消场次 / 未开课均在服务层校验（跨表状态，由 `BusinessError` 返回 409）。

## 统计口径（供成员 E 报表使用）

- 应到人数 = 场次有效预约数（`booking.status='confirmed'` 且场次未取消）
- 已出勤 = `attendance.status='attended'` 计数
- 缺席 = `attendance.status='absent'` 计数
- 未登记 = 应到 −（已出勤 + 缺席）
- 取消的预约不计入应到人数

## 函数依赖 / 候选键 / 范式

- 候选键：`id`、`booking_id`（UNIQUE）
- 函数依赖：`id → (booking_id, status, operator, operated_at, corrected_by, corrected_at)`；`booking_id → id, …`
- 所有非主属性完全依赖候选键、无传递依赖（场次/会员信息经外键引用）→ **3NF**

## 接口（前缀 `/api/attendance/`）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/?date=YYYY-MM-DD` | 教练本人（管理员全部）按日期的课程日程，含应到/已登记人数 |
| GET | `/sessions/{id}/roster/` | 场次预约名单（含 `unrecorded/attended/absent` 状态） |
| POST | `/sessions/{id}/attendance/` | 登记出勤 `{booking_id, status}`；重复提交幂等返回已有记录 |
| POST | `/sessions/{id}/attendance/{booking_id}/correct/` | 更正出勤记录（记录更正人与时间） |

错误码（`{"error": {"code", "message"}}`）：`attendance_forbidden`(403)、`session_cancelled` / `session_not_started` / `booking_cancelled` / `invalid_status`(409)、`session_not_found` / `booking_not_found` / `attendance_not_found`(404)。

## 索引

- `attendance.booking_id`：OneToOne 自带 UNIQUE 索引（JOIN / 反查均走它）
- `booking.session_id`：外键索引（按场次取名单）
- 若按场次聚合在大数据量下变慢，再考虑 `(session_id, status)` 复合索引——留给性能实验验证，不预先优化

## 测试

`attendance/tests/test_attendance.py`（13 个用例）：越权 403、取消场次/取消预约/未开课 409、
重复提交幂等且仅一条记录、未登记≠缺席、管理员权限、教练日程过滤、更正流程。
