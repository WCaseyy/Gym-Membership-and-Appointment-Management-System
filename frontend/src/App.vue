<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { auth, signOut } from './auth'
import { errorMessage } from './api'
import AppIcon from './components/AppIcon.vue'

const route = useRoute()
const router = useRouter()
const name = computed(() => auth.user?.display_name || auth.user?.username || '')
const role = computed(
  () => ({ member: '会员', trainer: '教练', admin: '管理员' })[auth.user?.role ?? 'member'],
)
const publicPage = computed(() => route.path === '/' || route.path === '/login')
const breadcrumb = computed(() => {
  if (route.path === '/memberships') return '我的会员资格'
  if (route.path === '/reports') return '运营报表'
  if (route.path === '/bookings') return '我的预约'
  if (route.path === '/coach/sessions') return '教练工作台'
  if (route.path.startsWith('/coach/sessions/')) return '预约名单'
  return '探索课程'
})
async function logout() {
  try {
    await signOut()
    await router.push('/login')
  } catch (error) {
    ElMessage.error(errorMessage(error))
  }
}
</script>
<template>
  <a href="#main-content" class="skip-link">跳转到主要内容</a>
  <RouterView v-if="publicPage" />
  <div v-else class="app-shell">
    <aside class="sidebar">
      <RouterLink to="/" class="brand">
        <span class="brand-mark">
          y
          <span>.</span>
        </span>
        <span>
          原力健身
          <small>YUANLI FITNESS</small>
        </span>
      </RouterLink>
      <div class="nav-caption">训练空间</div>
      <nav aria-label="主导航">
        <RouterLink to="/classes" class="nav-link">
          <AppIcon name="grid" />
          探索课程
          <AppIcon name="diagonal" class="nav-arrow" :size="16" />
        </RouterLink>
        <RouterLink v-if="auth.user?.role === 'member'" to="/bookings" class="nav-link">
          <AppIcon name="calendar" />
          我的预约
        </RouterLink>
        <RouterLink
          v-if="auth.user?.role === 'trainer' || auth.user?.role === 'admin'"
          to="/coach/sessions"
          class="nav-link"
        >
          <AppIcon name="grid" />
          教练工作台
        </RouterLink>
        <RouterLink v-if="auth.user?.role === 'member'" to="/memberships" class="nav-link">
          <AppIcon name="user" />我的会员资格
        </RouterLink>
        <RouterLink v-if="auth.user?.role === 'admin'" to="/reports" class="nav-link">
          <AppIcon name="grid" />运营报表
        </RouterLink>
        <a
          v-if="auth.user?.is_staff"
          href="/admin/"
          target="_blank"
          rel="noopener"
          class="nav-link"
        >
          <AppIcon name="grid" />
          管理后台
          <AppIcon name="diagonal" :size="16" />
        </a>
      </nav>
      <div class="sidebar-note">
        <span class="note-asterisk" aria-hidden="true">✳</span>
        <strong>
          为自己，
          <br />
          留一节课的时间。
        </strong>
        <span>YOUR TIME. YOUR PACE.</span>
      </div>
      <div class="profile">
        <div class="avatar">{{ name.slice(0, 1) }}</div>
        <div class="profile-name">
          <strong>{{ name }}</strong>
          <small>{{ role }}</small>
        </div>
        <button class="logout" @click="logout" aria-label="退出登录" title="退出登录">
          <AppIcon name="logout" :size="18" />
        </button>
      </div>
    </aside>
    <div class="main-shell">
      <header class="topbar">
        <span>
          训练空间
          <span class="breadcrumb-divider">/</span>
          <strong>{{ breadcrumb }}</strong>
        </span>
        <RouterLink to="/" class="topbar-home">
          原力首页
          <AppIcon name="diagonal" :size="14" />
        </RouterLink>
      </header>
      <main id="main-content" class="page-content"><RouterView /></main>
      <footer class="footer">
        <span>YUANLI FITNESS</span>
        <span>课程时间均为北京时间</span>
      </footer>
    </div>
  </div>
</template>
