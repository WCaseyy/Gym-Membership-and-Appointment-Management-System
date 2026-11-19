<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, errorMessage } from '../api'
import { auth } from '../auth'
import { dateText, dayKey, timeText } from '../format'
import type { Page, Session } from '../types'
import SessionCard from '../components/SessionCard.vue'

const sessions = ref<Session[]>([])
const count = ref(0)
const page = ref(1)
const route = useRoute()
const router = useRouter()
const source = computed(() => String(route.query.fromBooking || ''))
const kind = ref(
  ['group', 'personal'].includes(String(route.query.kind)) ? String(route.query.kind) : '',
)
const date = ref('')
const loading = ref(true)
const error = ref('')
const pending = ref<number | null>(null)
let generation = 0
const days = Array.from({ length: 8 }, (_, i) => {
  const d = new Date(Date.now() + i * 86400000)
  return {
    key: dayKey(d),
    label:
      i === 0
        ? '今天'
        : i === 1
          ? '明天'
          : new Intl.DateTimeFormat('zh-CN', {
              weekday: 'short',
              timeZone: 'Asia/Shanghai',
            }).format(d),
    number: new Intl.DateTimeFormat('zh-CN', { day: 'numeric', timeZone: 'Asia/Shanghai' })
      .format(d)
      .replace('日', ''),
  }
})
const name = computed(() => auth.user?.display_name || auth.user?.username)
async function load() {
  const current = ++generation
  loading.value = true
  error.value = ''
  const query = new URLSearchParams({ page: String(page.value) })
  if (kind.value) query.set('kind', kind.value)
  if (date.value) query.set('date', date.value)
  try {
    const result = await api<Page<Session>>(`/sessions/?${query}`)
    if (current === generation) {
      sessions.value = result.results
      count.value = result.count
    }
  } catch (e) {
    if (current === generation) error.value = errorMessage(e)
  } finally {
    if (current === generation) loading.value = false
  }
}
watch([kind, date], () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch(page, load)
onMounted(load)
function resetFilters() {
  date.value = ''
  kind.value = ''
}
async function book(session: Session) {
  try {
    await ElMessageBox.confirm(
      `${dateText(session.starts_at)} ${timeText(session.starts_at)} · ${session.trainer_name} · ${session.room_name}`,
      `${source.value ? '改期至' : '预约'}「${session.service.name}」`,
      { confirmButtonText: source.value ? '确认改期' : '确认预约', cancelButtonText: '暂不预约' },
    )
  } catch {
    return
  }
  pending.value = session.id
  try {
    await api(source.value ? `/bookings/${encodeURIComponent(source.value)}/reschedule/` : '/bookings/', { method: 'POST', body: JSON.stringify({ session_id: session.id }) })
    ElMessage.success(source.value ? '改期成功。' : '预约成功，可在「我的预约」中查看。')
    if (source.value) await router.push('/bookings')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    pending.value = null
    await load()
  }
}
</script>

<template>
  <section class="page-heading">
    <div>
      <span class="eyebrow">LET’S MAKE A MOVE</span>
      <h1>
        {{ source ? '选择改期场次' : '你好，' + name }}
        <span class="greeting-dot">.</span>
      </h1>
      <p v-if="source">正在为预约 #{{ source }} 选择新场次。确认成功后将释放原名额。</p><p v-else>今天，也留一点时间给自己。</p>
    </div>
    <RouterLink v-if="auth.user?.role === 'member'" to="/bookings" class="button button-outline">
      查看我的预约
      <AppIcon name="arrow" :size="17" />
    </RouterLink>
  </section>
  <section class="welcome-banner">
    <div class="banner-copy">
      <span class="tiny-label">YOUR NEXT SESSION</span>
      <h2>
        找到节奏。
        <br />
        然后，动起来。
      </h2>
      <p>团课一起练，私教专注练。</p>
    </div>
    <div class="banner-art" aria-hidden="true">
      <span class="motion-animated">
        LET’S
        <br />
        <i>MOVE.</i>
      </span>
      <div class="banner-orbit motion-animated"></div>
      <div class="banner-orbit second motion-animated"></div>
    </div>
    <span class="banner-corner" aria-hidden="true">↗</span>
  </section>
  <section class="catalog" aria-label="可预约课程">
    <div class="section-top">
      <div>
        <h2>
          探索课程
          <span class="count-badge">{{ count }}</span>
        </h2>
        <p class="muted">选个时间，预约一节喜欢的课。</p>
      </div>
      <div class="kind-tabs" role="group" aria-label="课程类型">
        <button
          v-for="item in [
            { key: '', label: '全部课程' },
            { key: 'group', label: '团体课程' },
            { key: 'personal', label: '私教训练' },
          ]"
          :key="item.key"
          :class="{ active: kind === item.key }"
          :aria-pressed="kind === item.key"
          @click="kind = item.key"
        >
          {{ item.label }}
        </button>
      </div>
    </div>
    <div class="date-filter">
      <button :class="{ active: !date }" @click="date = ''" :aria-pressed="!date">
        <span>不限日期</span>
        <strong>全部</strong>
      </button>
      <button
        v-for="day in days"
        :key="day.key"
        :class="{ active: date === day.key }"
        :aria-pressed="date === day.key"
        @click="date = day.key"
      >
        <span>{{ day.label }}</span>
        <strong>{{ day.number }}</strong>
      </button>
      <span class="date-note">
        <AppIcon name="calendar" :size="17" />
        按日期筛选
      </span>
    </div>
    <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon>
      <el-button text @click="load">重新加载</el-button>
    </el-alert>
    <div v-else-if="loading" class="cards-grid" aria-label="正在加载课程">
      <el-skeleton v-for="i in 3" :key="i" animated :rows="7" class="skeleton-card" />
    </div>
    <el-empty v-else-if="!sessions.length" description="没有符合条件的课程，试试其他日期或类型。">
      <el-button @click="resetFilters">查看全部课程</el-button>
    </el-empty>
    <div v-else class="cards-grid">
      <SessionCard
        v-for="session in sessions"
        :key="session.id"
        :session="session"
        :busy="pending === session.id"
        :rescheduling="Boolean(source)"
        :can-book="auth.user?.role === 'member'"
        @book="book"
      />
    </div>
    <el-pagination
      v-if="count > 24 && !error"
      v-model:current-page="page"
      :page-size="24"
      :total="count"
      layout="prev, pager, next"
      class="pagination"
    />
  </section>
</template>
