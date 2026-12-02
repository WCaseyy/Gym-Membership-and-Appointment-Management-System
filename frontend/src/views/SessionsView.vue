<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import { ElMessage, ElDialog } from 'element-plus'
import { api, errorMessage } from '../api'
import { auth } from '../auth'
import { dateText, timeText } from '../format'
import type { Page, Session } from '../types'
import CourseCalendar from '../components/CourseCalendar.vue'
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
const selected = ref<Session | null>(null)
const dialogOpen = ref(false)
function book(session: Session) {
  selected.value = session
  dialogOpen.value = true
}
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
async function confirmBooking() {
  const session = selected.value
  if (!session || pending.value !== null) return
  pending.value = session.id
  try {
    await api(source.value ? `/bookings/${encodeURIComponent(source.value)}/reschedule/` : '/bookings/', { method: 'POST', body: JSON.stringify({ session_id: session.id }) })
    dialogOpen.value = false
    ElMessage.success(source.value ? '改期成功。' : '预约成功，可在「我的预约」中查看。')
    if (source.value) await router.push('/bookings')
  } catch (e) {
    dialogOpen.value = false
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
      <span class="eyebrow">训练空间</span>
      <h1>
        {{ source ? '选择改期场次' : '你好，' + name }}
        <span class="greeting-dot">.</span>
      </h1>
      <p v-if="source">正在为预约 #{{ source }} 选择新场次。确认成功后将释放原名额。</p><p v-else>按日期或训练类型查找场次。</p>
    </div>
    <RouterLink v-if="auth.user?.role === 'member'" to="/bookings" class="button button-outline">
      查看我的预约
      <AppIcon name="arrow" :size="17" />
    </RouterLink>
  </section>
  <section v-if="!source" class="welcome-banner">
    <div class="banner-copy">
      <span class="tiny-label">课程预约</span>
      <h2>
        团体课程
        <br />
        与一对一私教
      </h2>
      <p>查看教练、时间与实时余位。</p>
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
    <div class="calendar-layout">
      <CourseCalendar v-model="date" :kind="kind" />
      <div class="day-results">
        <h3 aria-live="polite">{{ date ? dateText(date + 'T12:00:00+08:00') : '全部日期' }}<span v-if="!loading && !error"> · {{ count }} 节课</span></h3>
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
      </div>
    </div>
  </section>
  <ElDialog v-model="dialogOpen" class="reservation-dialog" :title="source ? '确认改期' : '确认预约'"
    width="min(440px, calc(100vw - 32px))" align-center append-to-body :show-close="pending === null"
    :close-on-click-modal="false" :close-on-press-escape="pending === null">
    <template v-if="selected">
      <div class="reservation-summary">
        <span>{{ selected.service.kind === 'personal' ? '一对一私教' : '团体课程' }}</span>
        <h3>{{ selected.service.name }}</h3>
        <p>{{ dateText(selected.starts_at) }} · 北京时间</p>
        <strong>{{ timeText(selected.starts_at) }} – {{ timeText(selected.ends_at) }}</strong>
      </div>
      <dl class="reservation-details">
        <div><dt><AppIcon name="user" :size="16" />授课教练</dt><dd>{{ selected.trainer_name }}</dd></div>
        <div><dt><AppIcon name="pin" :size="16" />训练场地</dt><dd>{{ selected.room_name }}</dd></div>
      </dl>
      <p class="reservation-policy">{{ source ? '改期成功后将释放原名额。' : '开课前可在“我的预约”中取消或改期。' }}</p>
    </template>
    <template #footer>
      <el-button :disabled="pending !== null" @click="dialogOpen = false">返回选课</el-button>
      <el-button type="primary" :loading="pending !== null" @click="confirmBooking">{{ source ? '确认改期' : '确认预约' }}</el-button>
    </template>
  </ElDialog>
</template>
