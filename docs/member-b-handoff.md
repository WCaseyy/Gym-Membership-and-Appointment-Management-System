# B：会员套餐与资格模块

本次修改基于仓库 main 分支提交 `9bfa0ef4b76404cc62e8088bb62de621ccdecdd4` 的源码快照，全部在本地完成，未向 GitHub 推送。

## 运行与演示

沿用 README 的 PostgreSQL、Python 和 Node 配置。在原项目环境执行：

```sh
python backend/manage.py migrate
python backend/manage.py seed_demo
python backend/manage.py test memberships.tests bookings.tests --noinput
python backend/manage.py makemigrations --check --dry-run
cd frontend
npm ci
npm run build
```

新增迁移不向现有会员自动赠送资格。现有业务数据请由管理员逐一开通；seed_demo 只为两个虚构演示会员在没有任何资格历史时发放套餐，不重置撤销记录。

管理员登录 `/admin/`，在“会员套餐”中创建套餐并添加服务，再在“会员资格”中选择会员、套餐、开始时间开通。结束时间根据套餐天数计算，不接受客户端篡改。首次开通后套餐名称、期限、说明及服务集合锁定；仍能关闭“允许新开通”。修改权益请新建不同名称的版本，例如“团课30天 v2”。

续期：资格列表勾选一条记录，执行“续期所选资格”。新增资格的开始时间为 `max(原结束时间, 当前时间)`，期限沿用原套餐。一次原记录只生成一条后继，重复操作返回同一后继；继续续期请选择新记录。已撤销资格请重新开通。不同套餐可直接开通新资格，保留全部历史。

撤销：进入资格详情，填写原因，点击“撤销资格”。撤销记录保留操作者、时间和首次原因；重复提交不覆盖历史。已有预约保留，新增预约、改期必须重新校验资格，取消仍按原规则执行。这是本实现采用的规则，请 A 集成时与组内约定核对。

会员登录后从菜单“我的会员资格”进入 `/memberships`。支持分页、刷新、错误重试，显示套餐服务、起止时间、当前/未来/过期/撤销、续期来源与撤销原因。

## 提供给 A 的实际接口

```python
from memberships.services import check_membership_eligibility, require_eligible_membership

result = check_membership_eligibility(
    member_id=member_id,
    service_id=session.service_id,
    starts_at=session.starts_at,
    ends_at=session.ends_at,
)
# EligibilityResult: allowed, code, message, membership_id（失败时为 None）

# 或在已有事务中直接拒绝非法操作：
membership_id = require_eligible_membership(
    member_id=member_id,
    service_id=session.service_id,
    starts_at=session.starts_at,
    ends_at=session.ends_at,
)
```

`check_membership_eligibility` 只读，不能单独保证与撤销并发时的正确性。预约和改期应在 `transaction.atomic` 中先锁会员 User，再锁课程场次、预约。资格开通、续期和撤销也首先锁同一会员行。不要在持有场次锁之后才锁会员，以免倒置既有锁顺序。改期应在同一事务里校验目标场次与资格，再更新预约；失败回滚由 A 的改期事务负责。

本次已在 `bookings/services.py` 的 `book_session` 中接入抛错版本；`cancel_booking` 无资格限制。对已成功预约的同一场次重复请求仍返回原记录（200），不重新发放名额，即使之后资格过期或撤销也保持幂等。

时间保存为带时区时间。资格区间采用 `[starts_at, ends_at)`，课程必须时长大于零，且满足：资格开始 <= 课程开始、课程结束 <= 资格结束。当前时间不作为课程资格判断的依据，未来资格可以预约对应未来课程。不能把两条各覆盖半节课的资格拼接为一条。多条资格时，任意同一条满足时间与服务即可。

错误码：`membership_required`（没有未撤销资格）、`membership_time_not_covered`（无单条资格覆盖整节课）、`membership_service_not_included`（覆盖时间的资格都不包含服务）、`invalid_membership_time`（课程时间非法）、`member_required`（账户非启用会员）。除账户错误 403 外，资格业务拒绝为 409；错误格式沿用 `error.code/message/fields`。

套餐 `is_active` 只控制新开通，停用不会抹掉已经发放的权益。资格状态字段 `active` 表示“未撤销”，不表示现在有效；请 E 查询有效资格时同时限制时间，不要只看 status。

## 接口与权限

`GET /api/memberships/?page=1`：仅当前登录会员自己的资格，分页大小 24，沿用 `{count,next,previous,results}`。忽略外部传入的 member_id，不提供其他会员详情或会员写入接口。管理员使用 Django Admin；要求有效 staff 且 role=admin 或 superuser。staff 教练也不能管理套餐和资格。所有写操作沿用会话认证和 CSRF。

## 给 C 的数据库设计说明

- `memberships_membershipplan`：套餐 ID、唯一版本名称、期限天数、说明、启用标志、权益锁定时间。
- `memberships_planservice`：套餐与已有 `scheduling_service` 的多对多关联；`(plan_id,service_id)` 唯一，禁止重复服务。
- `memberships_membership`：会员、套餐、起止时间、状态、续期来源、创建与撤销审计字段。外键引用原账户；不另建会员表或服务表。
- 候选键：套餐 id 或 name；关联表 id 或 `(plan_id,service_id)`；资格 id。非空 renewed_from_id 唯一，允许多条 NULL 初次开通记录，不能把它说成整表候选键。
- 主要函数依赖：plan.id -> name,duration_days,description,is_active,sealed_at；membership.id -> 其余属性；PlanService 的组合键决定关联身份。套餐服务独立成表，无逗号拼接字段；资格不重复复制套餐名称或会员资料。在上述业务依赖下满足 3NF；当前时间导出的状态不落库，避免随时间失真。
- 数据库约束：期限 >=1 天、资格结束 > 开始、合法撤销状态与审计字段相互一致、服务关联唯一、续期来源唯一。PROTECT 防止删除已引用的账户、套餐、服务和续期来源。
- 索引 `(member_id,status,ends_at)` 为资格候选过滤提供访问路径；实际性能需 F 使用真实规模和 EXPLAIN 验证，未预设加速效果。
- 跨表角色校验、套餐锁定、历史不可编辑和事务顺序由业务服务及 Admin 执行；不要用批量 ORM update/bulk_create 或原始 SQL 绕过这些入口。只有外键、CHECK 和 UNIQUE 是数据库直接强制的，不应在报告中把全部规则都称为数据库约束。

## 给 F 的合法样例与规则

使用 `grant_membership(actor=管理员, member_id=会员ID, plan_id=套餐ID, starts_at=带时区时间)` 造资格；套餐先创建 PlanService。不要直接创建会员资格，以免绕过权益锁定。预约课程要完整落在一条资格内，服务必须包含在该套餐中。计划功能的日期、教练、场地、容量仍遵守原系统规则。

已附模块测试覆盖正常、错误、到期边界、角色权限、续期幂等、套餐历史保护及实际预约接口；附并发测试覆盖资格撤销与预约的会员锁协议。实际执行结果及运行限制见 `member-b-validation.md`，不能把测试代码存在当成测试已通过。

## B 的报告正文草稿

项目背景：健身房课程预约需要同时考虑会员权益、课程资源和实际服务流程。仅区分登录用户与会员角色，不能解释该会员在目标日期是否拥有目标课程的服务权限。本模块引入套餐与带有效期的资格，将权益判断接入已有预约流程，并保留开通、续期和撤销的历史。

目标用户：会员查看权益并预约合法课程；管理员配置套餐、开通和维护资格；教练查看和提供服务；运营管理者基于业务记录进行统计。当前范围为单家健身房，不实现真实支付。

本模块采用 Vue 3 会员页面、DRF 只读本人查询接口和 Django Admin 管理操作，使用 PostgreSQL 的外键、CHECK、UNIQUE 和事务，配合应用层统一资格服务实现规则。未来、当前、过期状态由起止时间计算，撤销状态及审计记录持久化。套餐首次发放后锁定，后续权益调整创建新版本，从而保留历史解释。

小组信息与真实贡献待六人核对填写：姓名、角色、本科专业、实际实现内容、实际验证内容、AI 辅助说明。不得用虚构姓名、未运行的实验或未完成的集成功能补齐。本次代码由 AI 辅助生成和本地验证，B 应理解并审查后再提交，其他成员的贡献由本人确认。

## 给 D 的 70 秒录屏脚本

- 0–15 秒：管理员展示套餐包含服务与期限，给演示会员开通资格。
- 15–30 秒：会员打开“我的会员资格”，展示套餐、有效期和服务。
- 30–45 秒：预约包含且被完整覆盖的课程，显示成功。
- 45–60 秒：使用不含某服务或无资格的会员请求预约，展示后端的明确拒绝提示。
- 60–70 秒：管理员续期，会员刷新展示新资格与保留的旧记录。

录屏前由 B 实际复现全部步骤，数据库须是虚构演示数据；不能把上述脚本写成录制已完成。
