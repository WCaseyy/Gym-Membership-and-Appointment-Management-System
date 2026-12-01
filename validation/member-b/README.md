# 本地功能验证复现（可选，不是生产依赖）

原生 PostgreSQL 在本次受限运行环境中无法创建共享内存段，故此目录使用 PGlite 进行顺序功能验证。它不能证明原生 PostgreSQL 的并发加锁行为。正式并发验收请使用项目原来的 PostgreSQL 配置运行整个测试集。

依赖锁定在本目录 package-lock.json。服务器仅监听 127.0.0.1:55439，使用一次性的内存数据库，不读取原业务数据。关闭进程即丢弃该验证库。

终端一，在本目录执行：

```sh
npm ci
node server.mjs
```

终端二，在项目根目录执行（Python 环境须已安装 backend/requirements.txt）：

```sh
PYTHONPATH="$PWD/validation/member-b" PGSSLMODE=disable python backend/manage.py test memberships.tests.test_memberships.MembershipTests bookings.tests.test_booking.BookingTests bookings.tests.test_booking.AuthAndSeedTests --settings=verify_settings --keepdb --noinput
```

`--keepdb` 只用于绕开嵌入式数据库不能创建新数据库的限制，测试仍使用 Django TestCase 事务隔离；不要用该配置验证真实并发。PGlite 官方说明：https://pglite.dev/docs/pglite-socket

functional-tests.log 与 migrations.log 是本次真实运行的原始输出。migrations.log 来自独立重启后的空内存库，证明迁移可从空库执行。
