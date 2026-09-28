# 本地环境与常见问题

## 推荐环境

运行 `docker compose up -d db`，仅把 PostgreSQL 放在 Docker 中，数据存入项目命名的 gym_pgdata volume。后端和前端在电脑上运行，便于调试。

也可使用已安装的 PostgreSQL，创建独立数据库并填写 backend/.env。迁移用户需能创建 btree_gist，测试用户需能创建独立测试库。应用不支持 SQLite 替代，因为排斥约束和并发行为依赖 PostgreSQL。

## 本机便携环境

本机没有检测到 Docker／PostgreSQL，因此从 [PostgreSQL Windows 下载页](https://www.postgresql.org/download/windows/)推荐的 [EDB 二进制下载](https://www.enterprisedb.com/download-postgresql-binaries)准备了 PostgreSQL 17.11。

- 压缩包在 .local/postgresql.zip；bin、lib、share 解压到 .local/postgres/pgsql。
- 这些目录被 Git 忽略，不需提交。
- 启动：`powershell -NoProfile -ExecutionPolicy Bypass -File scripts/local-db.ps1 start`。
- 只监听 127.0.0.1:55432，不注册系统服务。
- 当前项目含中文路径，Windows initdb 在此路径发生 UTF-8 初始化错误。脚本使用 `%TEMP%/gym-coursework-<项目路径摘要>/` 的独立 ASCII 路径。
- 启动脚本会输出实际数据目录。临时目录用于本地演示，可能被系统清理；长期开发优先使用 Docker volume 或正常安装的 PostgreSQL，需要保留数据时使用 pg_dump 备份。
- 移动项目后路径摘要改变，会对应新数据目录。
- 其他成员无需复制便携环境，按 Docker／已安装 PostgreSQL 路线即可。

不要同时启动 Docker 与便携数据库占用同一端口。

## 后台启停

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/local-db.ps1 start
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-dev.ps1
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop-dev.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/local-db.ps1 stop
```

ExecutionPolicy 参数只影响当前进程。后台启动使用 --noreload，改动后端需重启；日常开发建议 README 的双终端方式。日志位于 .local。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| Python 命令不存在 | 安装 Python，或用自己的 python.exe 完整路径创建 .venv |
| 55432 已占用 | 检查现有数据库，不要启动第二套 |
| 数据库连接失败 | 检查运行状态和 backend/.env |
| btree_gist 创建失败 | 用户权限不足或缺少扩展，由数据库管理员配置 |
| 服务暂时不可用 | 检查 Django 8000 端口与 .local/api-error.log |
| CSRF／403 | 使用同一主机名，刷新取得新 token，检查角色 |
| 没有课程 | 运行 seed_demo 补充未来七天课程；检查筛选 |
| 后台不能改场次 | V1 有意限制，需要先实现与预约联动的事务服务 |
| 后端改动不生效 | 快捷脚本关闭重载，重启或改用双终端 |

## 示例数据与部署边界

seed_demo 仅允许 DEBUG=True，生成虚构账户、4 种服务、3 个场地和初始 28 个未来场次，最早一个私教场次为满员。重复执行保留已有密码和记录，补充缺少场次，不清空数据库。

当前默认账户和脚本只用于本地开发。生产部署需要独立密钥和数据库凭据、HTTPS、正式应用服务器、静态资源服务、允许的主机与来源、备份及多进程适用的登录限流。DEBUG=False 时会话和 CSRF Cookie 要求 HTTPS。
