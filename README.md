# Gym Membership and Appointment Management System

数据库课程项目，Track 1：Database Application Development。

## F 分支交付（2026-12-01）

本分支集成用户提供的 B/C 压缩包（C 含 A 改期与 D 出勤）及 main 的 E 报表，为成员 F 提供独立可运行的造数、集成、真实 HTTP 并发和查询性能实验。下文 v0.1 描述保留为基础版历史说明；本分支实际范围与结果以以下材料为准。

- [F 评估章节、实测表和贡献边界](docs/member-f-report.md)
- [空库启动、三规模实验和完整复现](docs/member-f-reproduction.md)
- [最终验收与待修复的报表问题](docs/member-f-acceptance.md)
- [原始日志、响应、数据库状态、执行计划和图表](validation/member-f/)

5 项 F 跨模块测试、三轮 18 项真实 HTTP 并发、最终 73 项模块回归和前端构建通过。1千/1万/10万预约的 12 项数据审计通过；5 项报表验收仍失败，见清单，不能把整个系统表述为已完全验收。未更改其他成员分支，也未合并本分支到 main。

## 项目状态

技术方案已于 2026-09-28 确定。当前 **v0.1 已可运行**：登录、课程筛选、预约、个人预约记录、取消预约、基础管理后台。界面名称“原力健身”可由小组修改。

前端已完成视觉更新：独立公开首页、自动循环的轻量动效、登录页、训练空间、课程插画卡片和预约记录。详见 [前端设计与参考来源](docs/frontend-design.md)。

- 团队：六人。
- 周期：七周；具体截止日期尚未记录。
- 开发方式：允许使用 AI Coding，成员负责理解、审查和验证各自交付内容。

## 已确定技术方案

| 层次 | 选型 |
| --- | --- |
| 前端 | Vue 3 + TypeScript + Vite |
| UI 组件 | Element Plus |
| 页面路由 | Vue Router |
| 后端 | Django + Django REST Framework |
| 数据访问与迁移 | Django ORM + Django Migrations |
| 数据库 | PostgreSQL |
| 基础管理后台 | Django Admin |

依赖已锁定于 `backend/requirements.txt` 和 `frontend/package-lock.json`。本机验证环境：Python 3.14.4、Node.js 24.20.0、PostgreSQL 17.11。建议组员使用 Python 3.13/3.14、Node.js 24、PostgreSQL 17。

## 文档

- [项目功能与六人分工完整方案](docs/项目功能与六人分工方案.md)：已完成内容、未来功能、逐人任务与验收。
- [技术决策与开发约定](docs/project-agreement.md)
- [每周进度表](docs/weekly-progress.md)：按功能独立负责，由组长每周汇总一次。
- [七周计划与第一周任务](docs/development-plan.md)
- [第一版设计与数据库解释](docs/architecture-v1.md)
- [API 接口约定](docs/api.md)
- [小组接手指南](docs/team-guide.md)
- [本地环境与常见问题](docs/local-development.md)
- [实际验收结果](docs/validation.md)

## 代码目录

```text
frontend/       Vue 界面
backend/        Django API、业务服务、迁移和测试
scripts/        数据生成和实验脚本
sql/            示例查询、索引实验和执行计划
docs/           需求、模型、接口、实验及报告材料
```

后端按 `accounts`（账户）、`scheduling`（排课）、`bookings`（预约）分模块。前端页面位于 `frontend/src/views`，统一请求位于 `api.ts`，数据类型位于 `types.ts`。

## 本机体验

开发服务器运行时访问 **http://127.0.0.1:5173**；后台为 **http://127.0.0.1:5173/admin/**。

首页无需登录；登录入口为 `/login`，登录后课程页为 `/classes`，预约记录为 `/bookings`。

| 账户 | 密码 | 用途 |
| --- | --- | --- |
| `member` | `GymDemo123!` | 会员预约、取消 |
| `member2` | `GymDemo123!` | 第二位会员，持有一条满员私教预约 |
| `trainer` | `GymDemo123!` | 教练角色，目前可浏览，工作台待开发 |
| `admin` | `GymDemo123!` | 管理后台 |

这些账户和课程为虚构演示数据，由 seed_demo 创建。当前只检查账户启用与会员角色，**尚未实现套餐有效期、权益、改期、签到或统计页面**。

组员 C 的后台入口、操作演示、ER 图、数据字典和测试结果见 [排课模块交付说明](docs/member-c-report.md)。

## 从新电脑启动

仓库：[WCaseyy/Gym-Membership-and-Appointment-Management-System](https://github.com/WCaseyy/Gym-Membership-and-Appointment-Management-System)。当前为私有仓库，组长需先在仓库 **Settings → Collaborators** 邀请组员；组员接受邀请后即可克隆或通过 **Code → Download ZIP** 下载。

建议开发成员使用 Git 克隆，便于后续提交自己的功能：

```powershell
git clone https://github.com/WCaseyy/Gym-Membership-and-Appointment-Management-System.git
cd Gym-Membership-and-Appointment-Management-System
```

准备 Python、Node.js，以及 PostgreSQL 或 Docker。以下 PowerShell 命令从项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
docker compose up -d db
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_demo
```

已有 `.env` 时不要覆盖。没有 Docker 的成员可使用已安装的 PostgreSQL，并调整 `backend/.env`，详见环境文档。数据库端口默认 55432。

终端一：

```powershell
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

终端二：

```powershell
cd frontend
npm ci
npm run dev
```

浏览器访问 http://127.0.0.1:5173 。不要在 localhost 和 127.0.0.1 之间混用登录。macOS/Linux 将 Python 路径换成 `.venv/bin/python`，复制配置使用 `cp`。

本机依赖、数据库和示例数据已准备好，也可以后台启动：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/local-db.ps1 start
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-dev.ps1
```

第一行仅用于本机便携 PostgreSQL，Docker 用户不需要。日志保存在 `.local/`。停止应用用 `scripts/stop-dev.ps1`；停止便携数据库用 `scripts/local-db.ps1 stop`。脚本启动后端关闭自动重载，改动后需重启；日常开发建议使用两个终端。

## 测试与构建

```powershell
.\.venv\Scripts\python.exe backend/manage.py test bookings.tests --noinput
.\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
cd frontend
npm run build
npm run test:e2e
```

后端测试使用独立 `test_gym` 数据库并在结束后删除它，开发用户需要创建测试库和安装 btree_gist 扩展的权限。演示 Compose／便携环境已满足。

E2E 要求安装 Chrome、启动前后端、执行 seed_demo，且 member 演示密码未修改。它调用真实 API，创建并取消预约，保留历史。推送代码后，GitHub Actions 自动运行后端测试和前端构建，结果见仓库的 Actions 页面；浏览器 E2E 目前在本地运行。

第一次阅读建议：设计文档 → 接口文档 → `backend/bookings/services.py` → `frontend/src/views/SessionsView.vue`。

## 参考项目

- Gymie：https://github.com/lubusIN/gymie —— 会员与健身房管理概念。
- Cal.diy：https://github.com/calcom/cal.diy —— 预约交互流程。
- Easy!Appointments：https://github.com/alextselegidis/easyappointments —— 服务与提供者组织方式。

参考业务概念，在统一技术栈中自行实现。实际引用的代码或素材须记录来源、版本与许可证，并在报告中注明。

本版业务代码与界面自行编写，未复制三个参考仓库的代码；框架和组件依赖遵守各自许可证。本版为本地课程开发环境，生产部署需要独立密钥、HTTPS、正式应用服务器、备份等配置。

## 最终交付

- 可访问的在线代码仓库，包含运行说明、数据库迁移、数据生成和测试脚本。
- 5–8 分钟演示视频及可访问链接。
- 按课程要求命名的 `XXXX-report.pdf`，包含小组信息、真实贡献、设计、实验、参考资料及交付链接。

在线仓库：https://github.com/WCaseyy/Gym-Membership-and-Appointment-Management-System 。演示视频尚未录制或上传。
