<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, errorMessage } from '../api'
import { dateText, dayKey, timeText } from '../format'
import type { Page, TrainerSession } from '../types'

const router = useRouter()
const today = dayKey(new Date())
const date = ref(today)
const sessions = ref<TrainerSession[]>([])
const loading = ref(true)
const error = ref('')
let generation = 0

async function load() {
  const current = ++generation
  loading.value = true
  error.value = ''
  try {
    const result = await api<Page<TrainerSession>>(
      `/attendance/?date=${encodeURIComponent(date.value)}`,
    )
    if (current === generation) sessions.value = result.results
  } catch (e) {
    if (current === generation) error.value = errorMessage(e)
  } finally {
    if (current === generation) loading.value = false
  }
}
watch(date, load)
onMounted(load)
</script>

<template>
  <section class="page-heading">
    <div>
      <span class="eyebrow">COACH CONSOLE</span>
      <h1>
        教练工作台
        <span class="greeting-dot">.</span>
      </h1>
      <p>按日期查看你的课程，进入场次完成出勤登记。</p>
    </div>
    <input v-model="date" type="date" class="date-input" aria-label="选择日期" />
  </section>

  <div v-if="loading" class="coach-loading">加载中…</div>
  <div v-else-if="error" class="coach-banner coach-banner-error">{{ error }}</div>
  <div v-else-if="sessions.length === 0" class="coach-loading">这一天暂无课程。</div>

  <section v-for="s in sessions" :key="s.id" class="coach-card">
    <div class="coach-card-main">
      <div class="coach-card-title">
        <strong>{{ s.service_name }}</strong>
        <span class="coach-chip" :class="s.status === 'cancelled' ? 'is-cancelled' : 'is-ok'">
          {{ s.status === 'cancelled' ? '已取消' : '已发布' }}
        </span>
        <span class="coach-chip">{{ s.room_name }}</span>
      </div>
      <div class="coach-card-time">
        {{ dateText(s.starts_at) }} {{ timeText(s.starts_at) }} – {{ timeText(s.ends_at) }}
      </div>
    </div>
    <div class="coach-card-side">
      <div class="coach-counts">
        应到 <strong>{{ s.reserved_count }}</strong> 人
        <span class="muted">/ 已登记 {{ s.recorded_count }} 人</span>
      </div>
      <RouterLink :to="`/coach/sessions/${s.id}/roster`" class="button button-dark">
        进入名单
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.date-input {
  border: 1px solid var(--border, #ddd);
  border-radius: 10px;
  padding: 8px 12px;
  font-size: 14px;
  background: #fff;
}
.coach-loading {
  padding: 48px 0;
  text-align: center;
  color: var(--muted, #8a919f);
}
.coach-banner {
  border-radius: 12px;
  padding: 12px 16px;
  margin: 8px 0;
}
.coach-banner-error {
  background: var(--red-weak, #fdeaea);
  color: var(--red, #dc2626);
}
.coach-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  background: var(--card, #fff);
  border: 1px solid var(--border, #e4e7ec);
  border-radius: 14px;
  padding: 16px 20px;
  margin-bottom: 12px;
}
.coach-card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
}
.coach-card-time {
  margin-top: 6px;
  color: var(--muted, #8a919f);
  font-size: 13px;
}
.coach-chip {
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--gray-chip, #eef0f3);
  color: var(--muted, #8a919f);
}
.coach-chip.is-ok {
  background: var(--green-weak, #e8f7ee);
  color: var(--green, #16a34a);
}
.coach-chip.is-cancelled {
  background: var(--red-weak, #fdeaea);
  color: var(--red, #dc2626);
}
.coach-card-side {
  display: flex;
  align-items: center;
  gap: 16px;
}
.coach-counts {
  font-size: 13px;
}
.coach-counts .muted {
  color: var(--muted, #8a919f);
}
</style>
