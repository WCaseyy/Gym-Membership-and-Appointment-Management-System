import { createRouter, createWebHistory } from 'vue-router'
import ProfileView from './views/ProfileView.vue'
import HomeView from './views/HomeView.vue'
import LoginView from './views/LoginView.vue'
import SessionsView from './views/SessionsView.vue'
import BookingsView from './views/BookingsView.vue'
import MembershipsView from './views/MembershipsView.vue'
import ReportsView from './views/ReportsView.vue'
import CoachSessionsView from './views/CoachSessionsView.vue'
import CoachRosterView from './views/CoachRosterView.vue'
import { auth, initializeAuth, landingPage } from './auth'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: HomeView, meta: { title: '原力健身 · 按你的节奏' } },
    { path: '/login', component: LoginView, meta: { title: '登录 · 原力健身' } },
    { path: '/classes', component: SessionsView, meta: { title: '探索课程 · 原力健身' } },
    { path: '/memberships', component: MembershipsView, meta: { title: '我的会员资格 · 原力健身' } },
    { path: '/reports', component: ReportsView, meta: { title: '运营报表 · 原力健身' } },
    { path: '/profile', component: ProfileView, meta: { title: '个人设置 · 原力健身' } },
    { path: '/bookings', component: BookingsView, meta: { title: '我的预约 · 原力健身' } },
    { path: '/coach/sessions', component: CoachSessionsView, meta: { title: '教练工作台 · 原力健身' } },
    { path: '/coach/sessions/:id/roster', component: CoachRosterView, props: true, meta: { title: '预约名单 · 原力健身' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    if (to.hash) return { el: to.hash }
    if (to.path !== from.path) return { top: 0 }
  },
})
router.beforeEach(async (to) => {
  try {
    await initializeAuth()
  } catch {
    return to.path === '/' || to.path === '/login' ? true : '/login'
  }
  if (!auth.user && to.path !== '/login' && to.path !== '/') return '/login'
  if (to.path === '/reports' && auth.user?.role !== 'admin') return '/classes'
  if (['/profile', '/memberships', '/bookings'].includes(to.path) && auth.user?.role !== 'member') return '/classes'
  if (auth.user && to.path === '/login') return landingPage()
  // 教练工作台仅教练与管理员可用（权限同时由后端校验）
  if (to.path.startsWith('/coach') && !['trainer', 'admin'].includes(auth.user?.role ?? '')) {
    return '/classes'
  }
})
router.afterEach((to) => {
  document.title = String(to.meta.title || '原力健身')
})
window.addEventListener('auth-expired', () => {
  auth.user = null
  if (!['/', '/login'].includes(router.currentRoute.value.path)) void router.push('/login')
})
