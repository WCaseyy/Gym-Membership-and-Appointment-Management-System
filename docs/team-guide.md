# 小组接手指南

采用“一项功能一名负责人，组长每周更新进度”的方式。完整范围与验收见 [项目功能与六人分工方案](项目功能与六人分工方案.md)。

## 每人先跑通基础版

按 README 运行，用 member 预约、刷新、取消，查看数据库对应记录。阅读第一版设计，理解服务、场次、预约的区别。

基础版已完成，[小组仓库](https://github.com/WCaseyy/Gym-Membership-and-Appointment-Management-System) 已建立为私有仓库。A 在 Settings → Collaborators 邀请组员，接受邀请后即可克隆。各人在自己的功能分支开发，使用独立本地数据库。不提交 .venv、.local、.env、node_modules 或真实数据。

```powershell
git clone https://github.com/WCaseyy/Gym-Membership-and-Appointment-Management-System.git
cd Gym-Membership-and-Appointment-Management-System
git switch -c feature/membership
```

示例分支 feature/membership 适用于 B；其他成员按模块命名。按 README 安装依赖、初始化各自数据库。完成并自测后提交代码：

```powershell
git status
git add .
git commit -m "Add membership module"
git push -u origin feature/membership
```

提交前查看 git status，确认没有本机配置和无关文件；提交说明按实际功能填写。A 每周合并功能分支到 main；开始下一阶段前切回 main 并执行 git pull --ff-only 获取更新。

也可分享 output/gym-v0.1-source.zip；更新后执行 python scripts/package-source.py 重新打包。源码包包含迁移、锁文件、文档和截图，不包含数据库或运行时。

## 独立功能分工

| 成员 | 完整负责的功能 | 主要代码位置 | 验收重点 |
| --- | --- | --- | --- |
| A 组长 | 预约、取消、改期及相应页面；每周整合和进度 | bookings、预约页面、公共入口 | 失败保留原预约，事务一致 |
| B | 套餐、会员资格、权益及预约接入、会员页面 | memberships、会员页面、权益校验入口 | 真正限制预约，保留资格历史 |
| C | 教练、可用时间、场地、排课修改／取消及页面 | scheduling、后台、可用时间页面、课程筛选 | 冲突保护，处理关联预约 |
| D | 教练工作台、课程名单、出勤及页面 | attendance、教练工作台 | 本人课程权限，登记不重复 |
| E | 统计 SQL、报表接口和页面 | reporting、统计页面、sql | 口径明确，可手算核对 |
| F | 造数、综合测试、并发和性能实验、复现及视频 | scripts、综合测试、sql、实验材料 | 真实结果，可重复执行 |

每位功能负责人自行完成数据表、后端、页面、测试与说明。管理员操作可使用 Django Admin。F 交付可运行工具和实验，不承担其他人的页面或缺陷修复。每人记录自己的报告材料，A 最终统稿。

## 每周一次更新与合并

各人提交“本周完成、证据链接、阻塞、下周目标、状态”；A 每周汇总到 [每周进度表](weekly-progress.md)，合并已自测完成的功能并运行主流程。

不设前后端交接任务、固定协作搭档或额外审查人；无需日报和固定多次会议。阻塞开发的问题可随时留言。

模块共用既有数据和接口；作者自己完成所需接入。公共文件冲突在 A 合并时处理。自己模块的缺陷由自己修复。

## AI Coding 模板

```text
先阅读 README.md、docs/architecture-v1.md、docs/api.md。
我的完整模块：……
本次小任务：……
允许修改：……
包含数据库、接口、页面和测试中的哪些部分：……
必须保留：接口兼容、事务锁顺序、历史、迁移。
验收：正常……；失败……；越权／并发……
先检查现有实现再修改，提供实际测试结果与已知限制。
公共接口、文件或表结构发生变化时，明确列出影响并更新文档。
```

## 开发底线

- 模型修改写新迁移，不改已共享执行的历史迁移，不更换 AUTH_USER_MODEL。
- 接口及相关页面由同一负责人保持一致；业务写入经过统一服务层。
- 作者自己运行相关测试与前端构建，再交 A 每周合并。
- 账号启用不等于会员资格，B 必须实现真正的权益校验。
- 取消场次不只是改一个状态，C 必须处理关联预约。
- 前端按钮限制不替代后端权限，基础测试不替代正式性能实验。
