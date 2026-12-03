<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api'
import { auth } from '../auth'
import type { User } from '../types'

const displayName = ref(auth.user?.display_name ?? '')
const email = ref(auth.user?.email ?? '')
const busy = ref(false)
const error = ref('')
const changed = computed(() => displayName.value.trim() !== auth.user?.display_name ||
  email.value.trim() !== auth.user?.email)

async function save() {
  if (!changed.value || busy.value) return
  error.value = ''
  busy.value = true
  try {
    const user = await api<User>('/auth/me/', {
      method: 'PATCH',
      body: JSON.stringify({ display_name: displayName.value.trim(), email: email.value.trim() }),
    })
    auth.user = user
    displayName.value = user.display_name
    email.value = user.email
    ElMessage.success('个人资料已保存。')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="page-heading"><div><h1>个人设置</h1><p>管理你的显示名称和联系邮箱。</p></div></section>
  <form class="profile-form" @submit.prevent="save">
    <header><div class="avatar">{{ (auth.user?.display_name || auth.user?.username || '').slice(0, 1) }}</div>
      <div><h2>会员资料</h2><small>登录账号 · {{ auth.user?.username }}</small></div>
    </header>
    <label for="profile-name">显示名称</label>
    <input id="profile-name" v-model="displayName" autocomplete="nickname" maxlength="80"
      :placeholder="auth.user?.username" :disabled="busy" />
    <small>留空时显示登录账号。</small>
    <label for="profile-email">联系邮箱</label>
    <input id="profile-email" v-model="email" type="email" maxlength="254" autocomplete="email"
      placeholder="选填" :disabled="busy" />
    <p v-if="error" role="alert">{{ error }}</p>
    <footer><el-button type="primary" native-type="submit" :loading="busy" :disabled="!changed">保存修改</el-button></footer>
  </form>
</template>

<style scoped>
.profile-form { max-width:540px; padding:clamp(20px,4vw,34px); border:1px solid var(--border);
  background:white; border-radius:16px; display:grid; gap:8px; }
.profile-form header { display:flex; gap:14px; align-items:center; padding-bottom:18px; border-bottom:1px solid var(--line); }
.profile-form .avatar { width:48px; height:48px; font-size:18px; }
.profile-form h2 { margin:0 0 3px; font-size:19px; color:var(--forest); }
.profile-form label { margin-top:14px; font-weight:600; font-size:14px; }
.profile-form small { color:var(--muted); }
.profile-form input { width:100%; min-height:44px; padding:10px 12px; border:1px solid var(--border); border-radius:9px; }
.profile-form footer { margin-top:16px; }
.profile-form [role=alert] { color:var(--red); }
</style>
