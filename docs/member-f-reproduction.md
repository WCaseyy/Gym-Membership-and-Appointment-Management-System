# 成员 F：独立实验复现

## 代码来源与运行边界

本分支基于 `main@b6f02cd5423ca416c81290252cbdf398e226323e`。B、C 以用户提供的压缩包为准；C 包已包含 A 的改期和 D 的出勤。本分支保留这些模块及 main 的 E 报表，合并公共配置、类型、路由、导航和演示初始化入口，使 F 的系统实验能独立运行。来源哈希见 `validation/member-f/provenance.json`。

F 自有实现位于 `backend/evaluation/`、两个 `*_evaluation` 管理命令、`scripts/evaluate.py`、`scripts/summarize-evaluation.py`、实验 SQL、CI 和本组文档。其他成员的业务模块仍归原作者，测试夹具接入 B 资格规则不等于 F 重写这些模块。

只使用原生 PostgreSQL；不使用 SQLite、PGlite 或模拟服务器证明锁正确性。工具不连接远端服务，不删除开发数据；实验写入只允许 `gym_f_*` 数据库，Django 自动测试使用独立 `test_gym_f_*` 库。遇到已存在的测试库会拒绝继续。造数遇到非空库直接拒绝，不隐式清空。测试结束后 Django 删除本次自动创建的测试库。

## 准备环境

沿用根 README 的 Python、Node 和 PostgreSQL 安装步骤。以下从仓库根目录执行。数据库账户需要创建独立数据库及安装 `btree_gist` 扩展的权限。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
docker compose up -d db
$env:POSTGRES_HOST='127.0.0.1'
$env:POSTGRES_PORT='55432'
$env:POSTGRES_USER='gym'
$env:POSTGRES_PASSWORD='gym-local-only' # 仅为仓库自带的本地演示配置
```

已安装 PostgreSQL 的成员直接设置自己的本地连接，不必再启动 Docker。实际 F 验证使用独立的本地 PostgreSQL 17.12、端口 55435、16 MB shared_buffers；这不修改项目默认连接。不要提交自己的 `.env` 或数据库目录。

## 迁移、启动和测试

```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py smoke --database gym_f_smoke
.\.venv\Scripts\python.exe scripts/evaluate.py tests --database gym_f_tests --rounds 3
```

`smoke` 从新库运行迁移、系统检查、迁移一致性检查和两次 `seed_demo`；第二次新增场次为 0。`tests` 运行 5 项 F 跨模块测试、三轮各 6 项真实 HTTP 并发测试及其他模块回归。HTTP 用例自动启动 Django LiveServer，经过真实 TCP、登录、CSRF、会话和业务接口，检查响应及最终数据库状态；不是把业务服务线程测试改名为 HTTP 测试。

需要查看应用时，用 smoke 库作为独立演示库：

```powershell
$env:POSTGRES_DB='gym_f_smoke'
$env:DJANGO_DEBUG='True'
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
# 另开终端，从 frontend 运行 npm ci 和 npm run dev
```

前端构建：`cd frontend; npm ci; npm run build`。本次本地使用 pnpm 导入既有 package-lock 后冻结安装，再执行相同的 build 脚本；未改依赖锁。未执行浏览器 E2E，不能把类型检查或 LiveServer 测试表述成浏览器验收。

## 分规模合法造数与索引实验

```powershell
foreach ($size in @(1000,10000,100000)) {
  .\.venv\Scripts\python.exe scripts/evaluate.py scale --database "gym_f_scale_$size" --size $size --seed 5003
}
.\.venv\Scripts\python.exe scripts/evaluate.py scale --database gym_f_repeat_1000 --size 1000 --seed 5003 --output validation/member-f/repeat-1000
.\.venv\Scripts\python.exe scripts/summarize-evaluation.py
.\.venv\Scripts\python.exe scripts/verify-evaluation.py
```

重跑时使用新的实验库名称，例如 `gym_f_scale_1000_run2`。工具不会替你删除原库。负向验收 `seed_evaluation --bookings 1000 --output ...` 指向非空库时应退出非零；数据量保持原值。

生成器固定种子 5003，以 2024-01-01 为历史起点，产生精确数量的预约、会员资格、服务、教练资格和可用时间、场次及出勤。该规模工作负载为团课，私教边界另由模块测试覆盖。约 20% 的预约取消，部分场次无人预约，出勤区分已到、缺席和未登记。批量写入用于生成历史实验数据，数据库约束全程启用，完成后额外执行 12 项跨表审计；任何审计失败导致整个造数事务回滚。合法生成数据不等于所有业务状态都具有生产代表性。

指纹比较基于固定顺序的逻辑记录，不包括自增主键和实际运行时的自动时间戳。同种子、同规模的逻辑内容必须相同。`seed.json` 记录规模、指纹和审计结果，`reproducibility.json` 保存本次两个空库的核对结果。

两条查询取自 E 的课程聚合和 NOT EXISTS 空场次查询，增加明确的中部 7 天筛选窗口以形成可复现查询负载。原始 SQL 和参数保存于各规模的 metadata；**不声称这些窗口已接入 E 的 HTTP 报表筛选**。测量比较现有全部索引与额外候选索引，绝不删除唯一、排斥约束或外键索引。

采用 ABBA 顺序：现有索引、候选索引、候选索引、现有索引。每批先预热两次，再测量五次，每个查询每个方案共 10 个有效测量。保存每次 `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` 及执行/规划时间。比较完整结果指纹，索引不应改变查询结果。候选索引在事务回滚后消失；原有索引保留。索引创建耗时不计入查询耗时。

本实验是热缓存 SQL 执行时间比较，未测冷启动、写放大、网络传输、持续压力或生产吞吐。各规模总时间跨度不同，同一个 7 天窗口的选择性也不同，不应用表中耗时直接推断全表扫描的规模复杂度。

## 尚未通过的上游验收

```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py contracts --database gym_f_contracts
```

该命令目前返回非零，并保留五项 E 报表问题的真实失败记录。它不是跳过测试或 expectedFailure；修复前应保持失败。CI 单独显示该步骤为非阻塞诊断，并上传证据；主功能与并发步骤仍必须通过。详见 [验收清单](member-f-acceptance.md)。

所有 `.log`、JSON、CSV 和 SVG 均在 `validation/member-f/`；已为该目录的日志增加 gitignore 例外。公开报告只使用合成数据，不上传原始任务 PDF、压缩包、本地依赖或数据库。
