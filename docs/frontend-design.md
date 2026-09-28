# 前端视觉设计与参考来源

更新日期：2026-09-28。保留 Vue 3、TypeScript、Element Plus 和现有 DRF 接口，未新增 npm 依赖。

## 设计范围

| 页面 | 路径 | 本次变化 |
| --- | --- | --- |
| 公开首页 | / | 简洁首屏、训练方式入口、自动循环 CSS 动效 |
| 登录 | /login | 品牌展示与表单分区，简短提示，返回首页 |
| 课程 | /classes | 统一导航、日期与类型筛选、课程插画、时长和余位 |
| 预约 | /bookings | 清晰的时间、课程、状态及取消入口 |

品牌色采用米白、炭黑、浅绿，课程封面用少量不同色调区分类型。中文使用系统无衬线字体，统一标题、正文和辅助信息层级；表单、按钮和状态用直接的操作性文案。课程名称和说明仍读取数据库，避免修改用户已有数据。

首页文案为“动起来。按你的节奏。”；会员课程页保留问候与预约入口；确认框、成功提示和空状态都说明实际操作结果。不显示尚未开发的会员权益、签到或分析指标。

## GitHub 参考

- [Inspira UI](https://github.com/unovue/inspira-ui)：参考轻量动效与组件化展示方向，查阅其仓库及组件目录。
- [shadcn-vue](https://github.com/unovue/shadcn-vue)：参考简洁的界面组织与组件风格。

本次只借鉴视觉方向，没有复制上述仓库源码、图片或模板，也没有安装其依赖。当前页面、SVG 插画、图标和 CSS 动效在本项目中编写。后续若直接引入第三方代码，需另行记录版本、来源及许可证。

## 实现位置

| 文件 | 职责 |
| --- | --- |
| frontend/src/style.css | 色彩、字体、布局、响应式、动效与 Element Plus 样式 |
| frontend/src/components/AppIcon.vue | 统一线条 SVG 图标 |
| frontend/src/components/MotionArt.vue | 首页和登录页的运动图形 |
| frontend/src/components/CourseArt.vue | 本地 SVG 课程插画 |
| frontend/src/components/SessionCard.vue | 真实场次数据、时长、余位和预约按钮 |
| frontend/src/views/HomeView.vue | 公开首页与自动动效 |
| frontend/src/App.vue | 登录后的导航与账户入口 |
| frontend/src/router.ts | 公开页面、登录保护、页面标题和滚动 |

组员开发新模块时，使用现有颜色变量、按钮、页面标题和间距规则。每人仍独立负责自己模块的页面，不新增统一前端负责人。

## 交互与可访问性

- 页面支持桌面、平板和手机布局；日期条在窄屏内横向滚动。
- 首页和登录页的环形图形持续摆动，环片错开运动，轨道及圆点循环旋转；登录后的课程横幅加入文字浮动和轨道旋转。进入页面自动播放，不显示播放／暂停按钮。
- 按本项目要求，三处装饰场景始终自动循环播放，包括浏览器报告 prefers-reduced-motion 的情况；该设置仍会关闭其他入场动画、过渡和滚动动效。不修改用户的系统或浏览器设置。
- 使用真实链接和按钮，保留键盘焦点与跳转主要内容入口。
- 状态同时使用文字与颜色，装饰图形对屏幕阅读器隐藏。
- 不依赖外部字体、图片 CDN 或动画库；构建和运行所需资源在项目内。

## 验收与截图

测试分别模拟 no-preference 和 reduce，检查首页、登录页和课程横幅的实际动画帧变化，并验证无播放／暂停按钮、真实预约／取消流程与手机布局。实际执行结果见 [验收记录](validation.md)。

- [首页桌面截图](screenshots/home-desktop.png)
- [首页手机截图](screenshots/home-mobile.png)
- [登录桌面截图](screenshots/login-desktop.png)
- [课程桌面截图](screenshots/classes-desktop.png)
- [单张课程卡片](screenshots/course-card.png)
- [预约桌面截图](screenshots/bookings-desktop.png)
- [预约手机截图](screenshots/bookings-mobile.png)

后端接口与数据库设计未调整；Django Admin 仍使用框架管理界面。测试会产生并取消演示预约，保留真实取消历史。
