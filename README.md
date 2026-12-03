# 原力健身 · 会员与预约管理系统

数据库课程项目 Track 1。会员按套餐权益预约或改期，教练按场次登记出勤，管理员管理排课并核对预约、课时、出勤与场地使用率。界面为 Vue 3 / TypeScript，后端为 Django / Django REST Framework，数据库为 PostgreSQL。

## 从空库启动

建议使用 Python 3.13 或 3.14、Node.js 24 和 PostgreSQL 17。以下 PowerShell 命令从解压后的项目根目录执行。使用 Docker 时需先启动 Docker 引擎。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
docker compose up -d --wait db
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_demo
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

保持后端终端运行，在项目根目录打开第二个终端：

```powershell
npm.cmd --prefix frontend run dev
```

打开 [本机首页](http://127.0.0.1:5173/)。已有本机 PostgreSQL 时，可配置 `backend/.env` 并跳过 Docker 命令。Compose 默认使用本机 55432 端口，迁移需要数据库用户有权安装 `btree_gist`。macOS/Linux 使用 `.venv/bin/python` 和 `npm`。更多环境设置见[本地开发说明](docs/local-development.md)。

## 账号与演示路线

首次初始化时，下列本地演示账户的密码为 `GymDemo123!`。不同角色可使用独立浏览器会话，或退出后切换。所有日期按北京时间显示。

| 登录账号 | 工作入口 | 可演示的操作 |
| --- | --- | --- |
| member / member2 | [会员课程](http://127.0.0.1:5173/classes) | 查看套餐资格、选择有名额的场次、预约、改期、取消和查看历史 |
| trainer | [教练工作台](http://127.0.0.1:5173/coach/sessions) | 查看本人日程、预约名单、登记和更正出勤 |
| admin | [运营报表](http://127.0.0.1:5173/reports) · [管理后台](http://127.0.0.1:5173/admin/) | 筛选报表，管理场地、排课及会员资格，查询出勤记录 |

### 管理后台工作台

首页按当前账号权限显示三项可点击的清单：北京日期当天已发布的场次、这些场次的有效预约，以及当前生效且将在未来 7 天内到期的会员资格。资格按记录计数。同一会员持有多份资格时分别列出。排课人员可从场次列表查看已预约人数与容量，有预约查看权限时可直接进入该场次的有效预约清单。后台也提供新增场次和开通会员资格的快捷入口。

### 现场演示出勤联动

1. 用 `admin` 打开运营报表，选择初始化命令打印的日期，点击「查询」和「出勤统计」。找到场地为「出勤演示室」的「舒展瑜伽」。首次建样时，已签到、缺勤、未登记各 1 人；出勤率按已登记人数计算，为 50%。
2. 用 `trainer` 在教练工作台选择同一天，进入该场次名单。为「演示会员·小陈」点击「出勤」。
3. 回到管理员报表，点击「查询」。同一行变为 2 人已签到、1 人缺勤、0 人未登记，出勤率为 66.7%。Django 后台的出勤表提供只读查询；需要更正时从工作台操作，更正人与时间随记录保存。

`seed_demo` 创建未来七天的课程，并创建一节已结束的历史演示课。同一天重复运行会保留已登记结果和已有账号密码。通常可在「今天」找到该场次；午夜第一分钟可能使用前一天，请以命令输出日期为准。已有数据库若已停用教学资格、存在时段冲突或演示会员权益过期，命令会说明跳过原因。

## 代码与数据库设计

| 目录 | 内容 |
| --- | --- |
| backend/ | accounts 账户、memberships 资格、scheduling 排课、bookings 预约、attendance 出勤、reports 报表及各模块迁移 |
| frontend/ | 会员、教练、管理员页面及 Chrome 端到端测试 |
| sql/ | 资格判断、报表核对和索引实验 SQL |
| scripts/ 和 validation/ | 本地启停、实验运行脚本、原始日志及执行计划 |
| docs/ | [接口与指标](docs/api.md)、[成员分工](docs/项目功能与六人分工方案.md)、[历史版本说明](docs/历史版本说明.md) |

预约和改期结合事务、行锁与数据库约束保护名额和档期。课程和出勤明细默认每页 20 条；课程指标按完整筛选区间汇总。场地使用率的分母取自场地每日营业时间，未配置时显示「—」。可用[统计 SQL](sql/reporting-queries.sql)核对结果。

## 运行验证

从项目根目录运行。数据库用户需有创建独立测试库的权限。Chrome 端到端测试还需要本机已安装 Chrome、开发服务已启动且已导入演示数据。

```powershell
.\.venv\Scripts\python.exe backend/manage.py check
.\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe backend/manage.py test bookings.tests memberships.tests attendance.tests scheduling.tests evaluation.tests evaluation.contracts reports.tests --noinput
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e
```

本版在 PostgreSQL 上通过 98 项后端测试、10 项 Chrome 端到端测试及前端生产构建。如果本机使用网络代理，请将 localhost 和 127.0.0.1 加入免代理列表。

实验设置、数据生成、并发场景和查询耗时见 [F 的实验章节](docs/member-f-report.md)及[复现步骤](docs/member-f-reproduction.md)。各分支原始记录保留当时的版本和测试结果。

## 课程交付

[源码仓库](https://github.com/WCaseyy/Gym-Membership-and-Appointment-Management-System)。提交前需确认教师可访问最终提交。最终报告 `XXXX-report.pdf` 和 5–8 分钟演示视频的可访问链接仍待小组补入。
