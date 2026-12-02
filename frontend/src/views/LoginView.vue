<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { auth, signIn } from '../auth'
import { errorMessage } from '../api'
import MotionArt from '../components/MotionArt.vue'
import AppIcon from '../components/AppIcon.vue'

const username = ref('')
const password = ref('')
const busy = ref(false)
const error = ref('')
const router = useRouter()
async function submit() {
  if (busy.value) return
  error.value = ''
  if (!username.value.trim() || !password.value) {
    error.value = '请输入用户名和密码。'
    return
  }
  busy.value = true
  try {
    await signIn(username.value.trim(), password.value)
    await router.push(auth.user?.role === 'trainer' ? '/coach/sessions' : '/classes')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <section class="login-story">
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
      <div class="login-copy">
        <span class="eyebrow">YOUR TIME. YOUR PACE.</span>
        <h1>
          把这一小时，
          <br />
          留给自己。
        </h1>
        <p>训练有安排，运动有期待。</p>
      </div>
      <MotionArt compact />
      <span class="login-story-foot">MOVE A LITTLE. FEEL A LOT.</span>
    </section>
    <main id="main-content" class="login-form-side">
      <RouterLink to="/" class="login-back">
        <AppIcon name="back" :size="17" />
        返回首页
      </RouterLink>
      <div class="login-form-wrap">

        <h2>欢迎回来</h2>
        <p class="muted">使用会员、教练或管理员账号登录。</p>
        <form @submit.prevent="submit" class="login-form">
          <label for="username">用户名</label>
          <el-input
            id="username"
            v-model="username"
            placeholder="输入你的用户名"
            size="large"
            autocomplete="username"
          />
          <label for="password">密码</label>
          <el-input
            id="password"
            v-model="password"
            type="password"
            show-password
            placeholder="输入密码"
            size="large"
            autocomplete="current-password"
          />
          <el-alert
            v-if="error"
            :title="error"
            type="error"
            :closable="false"
            show-icon
            role="alert"
          />
          <el-button
            type="primary"
            size="large"
            native-type="submit"
            :loading="busy"
            class="login-submit"
          >
            登录
            <AppIcon name="arrow" :size="18" />
          </el-button>
        </form>
        <div class="login-help">
          <AppIcon name="user" :size="18" />
          <p>
            还没有账户？
            <br />
            <span>请联系健身房前台开通。</span>
          </p>
        </div>
      </div>
      <span class="login-footnote">原力健身 · 把运动放进日常</span>
    </main>
  </div>
</template>
