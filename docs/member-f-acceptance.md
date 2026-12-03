# 成员 F：最终验收与遗留问题

> 本文保留 F 分支原始验收记录。合并版的报表实现和当前验收状态见 [项目 README](../README.md#运行验证)。

验证日期：2026-12-01。只把实际执行结果列为通过。

| 项目 | 状态 | 证据 |
| --- | --- | --- |
| 空库迁移、btree_gist、模型迁移一致性 | 通过 | `validation/member-f/smoke-migrations.log`、`migration-consistency.log` |
| 演示造数重复执行、已有课程不重复新增 | 通过，第二次新增 0 场次 | `seed-demo-first.log`、`seed-demo-second.log` |
| F 跨模块流程 | 5/5 通过 | `integration.log` |
| 六类真实 HTTP 并发 | 3 轮共 18/18 通过 | `http-round-*.log` 与 `http/round-*.json` |
| A/B/C/D 原模块回归 | 最终 73/73 通过 | `module-regression.log`、`regression-gym_f_tests-status.json` |
| 前端 TypeScript 与生产构建 | 通过 | `frontend-build.log` |
| 1千、1万、10万条预约生成 | 通过，12 项审计全部为 0 | `scale-*/seed.json` |
| 固定种子重复生成 | 两个空库逻辑指纹一致 | `reproducibility.json` |
| 两条查询优化前后结果一致、索引回滚 | 通过 | `scale-*/timings.csv`、`plans.json`、`post-run-verification.json` |
| 非空库和非实验库写入保护 | 通过 | `safety.json` 及对应日志 |
| 浏览器 E2E、真实多用户持续吞吐 | 未执行 | 不作通过声明 |
| 全系统最终交付 | 尚不能判定全部通过 | 下列上游问题需对应作者修复 |

首次回归 73 项中有 1 项失败：B 包保留了旧版“管理员编辑场次一律 403”的断言，而 C 已实现受限编辑。F 将该断言改为“非法表单重新显示且数据不变”，同时给 A 改期、C 并发测试夹具补上 B 所要求的合法资格。没有通过放宽生产规则来让测试通过。原始失败保留在 `module-regression-initial.log`；最初 `tests-gym_f_tests-status.json` 的非零退出也是历史事实，最终独立回归结果见 `regression-gym_f_tests-status.json`。

## 待 E 修复的可复现问题

以下由 `backend/evaluation/contracts.py` 独立重现。根据任务分工，F 提交复现和证据，未代替 E 修改业务报表。

| 编号 | 实际表现 | 应有结果/建议 | 测试 |
| --- | --- | --- | --- |
| E-01 | 匿名 GET `/api/reports/sessions/` 返回 200 | 后端拒绝未认证访问；统一检查所有报表入口 | `test_anonymous_cannot_read_operational_reports` |
| E-02 | 普通会员读取运营报表返回 200 | 管理员权限必须由后端执行，前端隐藏导航不足以保护 | `test_member_cannot_read_operational_reports` |
| E-03 | 取消场次仍计入 API 的教练 session_count，但 E SQL 排除取消场次 | API 与 SQL 统一口径 | `test_cancelled_trainer_session_count_matches_sql_definition` |
| E-04 | 输入 date_from/date_to 后仍返回窗口外场次 | 确认并实现日期、服务、教练筛选接口约定 | `test_report_date_filter_excludes_other_dates` |
| E-05 | 出勤报表未提供 unrecorded_count | 明确列出未登记，保持缺席与未登记区分 | `test_unrecorded_attendance_has_explicit_count` |

五项失败均保存于 `upstream-contracts.log`，不是未执行项目。另据当前代码检查，场地使用率及其营业时长分母、跨窗口占用裁切仍需 E 完成；F 不将其写作已验收。日期参数名称应由 A/E 最终统一，F 当前用例给出明确、可修改的接口验收约定。

## 提交前清单

- [x] 保留各模块迁移，不改已共享的迁移历史。
- [x] 合成数据专库隔离；不提交真实数据、配置密钥、运行时或数据库目录。
- [x] 保存成功及失败路径的响应与最终状态。
- [x] 报告中的实验数字可追溯到原始 CSV/JSON；没有预设加速倍数。
- [x] 来源与贡献分开记录，C/B 原作者验证记录不算作本次 F 的测试证据。
- [ ] E 修复上述验收问题后重跑 `contracts` 并由整合负责人冻结功能。
- [ ] 由小组完成最终视频、在线演示及最终课程报告；F 材料不能代替整组交付。

