# B 模块实际验证记录

验证日期：2026-11-03（北京时间）。全部操作在本地完成，未修改远程仓库。

## 已执行并通过

- Python 3.13.9、Django 5.2.17、DRF 3.16.1，沿用仓库锁定依赖。
- Node 25.8.0：`npm ci` 成功，`npm run build` 成功（TypeScript 检查与 Vite 构建）；没有修改前端依赖版本。
- 修改的 Vue/TypeScript 文件通过 Prettier 检查。
- Django `check` 无问题；`makemigrations --check --dry-run` 输出 `No changes detected`。
- 从空库执行全部迁移，包括原有 btree_gist 排课约束及本次 memberships 迁移，成功。
- `MembershipTests`、原有 `BookingTests`、`AuthAndSeedTests` 共 **40 项功能测试通过**。包含本人资格权限、管理员开通/续期/撤销、旧套餐保护、服务及时间边界、预约资格拒绝与允许、过期/撤销后取消、原预约和 CSRF 等回归。
- seed_demo 生成 28 个场次，两个演示会员拥有全服务资格；重复执行保留原密码、预约和资格历史（由既有回归测试验证）。
- 浏览器实际登录虚构 member 账户，打开 `/memberships`，看到当前有效套餐、起止时间和四项服务。桌面布局已目视检查；390px 手机宽度测得 document.scrollWidth=390，卡片宽度=316，无横向溢出。

功能测试数据库为 PostgreSQL 18.6 / PGlite 0.5.14（WASM），启用了 btree_gist 扩展；未将其作为原生 PostgreSQL 17 并发验证。原始测试和迁移日志、可选复现环境在 `validation/member-b/`。

## 未完成的原生数据库验证

已准备原生 PostgreSQL 17.6，但 initdb 因 `shmget: Operation not permitted` 无法启动。因此原有 3 项预约并发测试及新增 1 项“撤销资格与预约竞争”测试 **未在原生 PostgreSQL 上运行**，不计入上述 40 项通过结果。

使用项目正常 PostgreSQL 环境执行：

```sh
python backend/manage.py test memberships.tests bookings.tests --noinput
```

该命令包含全部 44 项测试。CI 配置已在本地更新为运行两个模块；尚未推送，因此不能声称 GitHub Actions 已通过。

## 提交与演示边界

- 本次没有推送 GitHub、创建远程分支、PR 或改变仓库权限。
- 改期功能属于 A；本次提供资格校验接口，尚未验证 A 的未来改期实现。
- 报告草稿、70 秒录屏脚本已提供；成员姓名、本科专业与最终贡献需要小组核对，视频尚未录制。
- 前端完整 Playwright 套件未运行，本次 UI 验证为手动浏览器检查；无资格/过期等后端状态由功能测试覆盖。
- 套餐锁定和资格历史保护依赖受控业务入口；直接 SQL 或批量 ORM 写入不会自动运行模型方法和权限检查。
