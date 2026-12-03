# 组员 C｜教练、场地与排课管理

## 功能与验收结果

本模块在现有 Django Admin 中提供教练授课资格、教练可用时间和课程场次管理。管理员先给教练分配服务资格，再按具体日期登记可用时间，最后选择教练、服务、场地、上课时间和容量来发布场次。列表支持按教练、服务类型和状态筛选。

| 验收场景 | 实际结果 |
| --- | --- |
| 无授课资格，或一条可用区间无法覆盖整节课 | 后台拒绝发布并提示原因 |
| 教练或场地撞课 | 后台拒绝；首尾相接的场次可以发布 |
| 团课超过场地上限或私教容量大于 1 | 返回容量错误 |
| 已有 8 条有效预约，容量尝试降至 5 | 后台拒绝，场次容量保持 8 |
| 已有有效预约时尝试改时间或教练 | 后台拒绝。服务修改也受保护，因为服务会影响会员资格 |
| 撤销资格或收缩唯一覆盖的可用区间 | 后台拒绝；有另一条完整覆盖的可用时间时允许撤销原区间 |
| 管理员取消场次 | 场次保存原因和时间，有效预约同步取消，既有取消记录保留原原因，会员端课程目录移除场次，预约历史标记为场次取消 |
| 未获相应模型权限的后台账户提交取消 | 返回 HTTP 403 |
| 管理员取消场次与会员预约并发 | 最终有效预约数为 0。若预约先成功，该预约随场次一起取消并保留历史 |
| 管理员降低容量与会员预约并发 | 最终有效预约人数不超过场次容量。若新预约先占位，容量修改被表单拒绝 |

在 PostgreSQL 17.12、Django 5.2.17 下运行全量后端测试，**49 项全部通过，其中 C 新增 11 项**。空库迁移、迁移一致性检查、Vue 类型检查及生产构建均通过。用原版项目在单独数据库生成 28 个场次和 1 条预约后升级，原场次和预约字段比对一致，新建 4 条教练服务资格和 28 条教练可用时间。升级后重跑 `seed_demo` 新增场次数为 0。原始后端测试输出见 [member-c-test-results.txt](member-c-test-results.txt)。

## 操作与演示

在项目根目录沿用 [README 的 Windows 启动流程](../README.md)。已有项目环境时，执行 `.\.venv\Scripts\python.exe backend/manage.py migrate` 更新数据库，再启动后端。新演示环境可执行 `.\.venv\Scripts\python.exe backend/manage.py seed_demo` 创建示例。

- 打开 [Django Admin](http://127.0.0.1:8000/admin/)，本地新建演示库可用 `admin / GymDemo123!` 登录。C 的后台操作只需要启动数据库和 Django。
- 在「教练授课资格」设置教练与服务，勾选「有效」。在「教练可用时间」登记教练某日的区间，例如八天后的 14:00–16:00。
- 在「课程场次」发布同一教练 14:00–15:00 的场次。用另一间空闲场地尝试创建 14:30–15:30 的同教练场次，验证撞课提示。创建 15:00–16:00 的场次可以成功。
- 用 Vue 会员端的演示账户先预约合法场次，再回到后台场次详情点击「取消此场次」，填写原因并确认。刷新会员的「我的预约」，可以看到「场次取消」。后台场次详情保留取消原因和取消时间。

分工表给 C 的视频时段是 **1:40–2:50**。可以用约 20 秒展示资格与可用时间，20 秒展示排课和冲突拦截，30 秒展示取消前后的预约状态。

## ER 图与当前数据库关系

以下实体和关系已由所交付的源码支持，包含原项目中的账户、预约、改期和出勤。B 的套餐与会员资格表、E 的统计视图需要取得相应分支的迁移和 SQL 后补入最终全组材料。

```mermaid
erDiagram
    USER ||--o{ TRAINER_QUALIFICATION : qualifies
    SERVICE ||--o{ TRAINER_QUALIFICATION : permits
    USER ||--o{ TRAINER_AVAILABILITY : provides
    USER ||--o{ SESSION : teaches
    SERVICE ||--o{ SESSION : offers
    ROOM ||--o{ SESSION : hosts
    USER ||--o{ BOOKING : makes
    SESSION ||--o{ BOOKING : receives
    BOOKING o|--o| BOOKING : replaces
    BOOKING ||--o| ATTENDANCE : records
    USER ||--o{ ATTENDANCE : registers
    USER o|--o{ ATTENDANCE : corrects
```

## 数据字典

| 表 | 主键与其他候选键 | 业务字段和约束 |
| --- | --- | --- |
| `accounts_user` | `id`，`username` | `role` 区分会员、教练、管理员，`is_active` 记录账户状态，`is_staff` 控制后台访问，表内另含 Django 认证字段 |
| `scheduling_service` | `id`，`name` | `kind` 仅为 `group` 或 `personal`，存储介绍与级别 |
| `scheduling_room` | `id`，`name` | `capacity` 至少为 1 |
| `scheduling_trainerqualification` | `id`，`(trainer_id, service_id)` | 两个外键分别连接账户与服务。`is_active` 表示资格有效，可以在后台撤销和恢复 |
| `scheduling_traineravailability` | `id`，`(trainer_id, starts_at, ends_at)` | 账户外键、带时区起止时间和 `is_active`，结束必须晚于开始 |
| `scheduling_session` | `id` | 服务、教练、场地外键以及带时区起止时间、容量、状态。`cancel_reason` 和 `cancelled_at` 记录后台取消。历史取消记录在升级后可以保留空原因和时间 |
| `bookings_booking` | `id` | 会员和场次外键，状态、创建时间、取消时间及来源；`previous_id` 是可空唯一自外键。有效预约子集中 `(member_id, session_id)` 唯一 |
| `attendance_attendance` | `id`，`booking_id` | 预约外键唯一，记录登记人、登记时间、状态及可空的更正信息。没有出勤记录表示未登记 |

## 范式、约束与事务

教练资格中，`(trainer_id, service_id) → is_active`。可用时间中，`(trainer_id, starts_at, ends_at) → is_active`。这两张表以唯一约束保留业务候选键，减少重复记录。场次的教练、服务、场地、时间和容量由场次编号决定，教练名字、服务名称与场地上限各自保留在关联实体。场次容量是场次自己的名额，可小于场地上限。预约属于单个会员和单个场次，出勤记录通过唯一预约外键单独关联。按列出的业务函数依赖，这些关系满足第三范式。

数据库保留原来的两条 GiST 排斥约束，分别禁止已发布场次在同一教练或场地下重叠，采用半开区间 `[开始, 结束)`。已有的 `(status, starts_at)` 索引用于按状态和时间查场次。新增唯一约束支持按教练及服务查询资格，以及按教练定位可用区间。跨表规则由 Django Admin 的写入校验和事务落实。排课要求有一条完整覆盖整节课的有效可用区间，允许不同区间重叠，撤销时只保护未开始且已发布的场次。

后台发布或编辑先锁目标教练，再锁场地，编辑时随后锁场次。资格和可用时间的编辑共用教练锁。已有预约时，在持有场次锁后重新统计有效预约。预约、改期和出勤继续使用原项目的场次行锁。C 的取消操作只锁场次，更新场次状态后批量更新关联有效预约，不再申请会员行锁。场次和预约在同一事务提交，重复取消保留首次原因和取消时间。已开始或已取消场次在后台只读。

直接通过脚本写模型时，应在事务中调用 `scheduling.services.validate_session` 再保存，或保证导入数据预先满足同一组业务规则与运行约定。数据库排斥、唯一性和单表检查仍对直接写入生效。报表接入时可用 `Session.status='cancelled'` 判定已取消场次，用 `Booking.cancel_reason='session'` 识别课堂取消产生的预约状态，取消记录不计入有效预约或应到人数。

旧数据迁移按原已发布的未来场次补齐教练服务资格，并为每个场次建立与原排课完全一致的可用时间。该迁移适合原分支已经导入示例数据的数据库，完成后可由管理员调整实际资质和班次。
