<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { dayKey } from '../format'
import { api, errorMessage } from '../api'
import type { AttendanceReportItem, SessionReportItem, TrainerWorkloadItem } from '../types'

const loading = ref(false)
const errorMsg = ref('')
const tabs = {
  sessions: '课程统计',
  trainers: '教练工作量',
  attendance: '出勤统计',
  rooms: '场地使用率',
} as const
type Tab = keyof typeof tabs
const activeTab = ref<Tab>('sessions')
const loaded = new Set<Tab>()
let optionsLoaded = false
let appliedQuery = ''

type Option = { id: number; name: string }
type RoomRow = {
  room_id: number
  room_name: string
  scheduled_hours: number
  available_hours: number | null
  utilization: number | null
}

const dateFrom = ref(dayKey(new Date()))
const dateTo = ref(dayKey(new Date(Date.now() + 7 * 86400000)))
const trainerId = ref('')
const serviceId = ref('')
const options = ref<{ services: Option[]; trainers: Option[] }>({ services: [], trainers: [] })
const roomRows = ref<RoomRow[]>([])
const sessionRows = ref<SessionReportItem[]>([])
const trainerRows = ref<TrainerWorkloadItem[]>([])
const attendanceRows = ref<AttendanceReportItem[]>([])

type PageInfo = { page: number; pages: number; count: number }
type DetailPage<T> = PageInfo & { results: T[] }
type SessionSummary = { published_count: number; confirmed_count: number; capacity: number }
const summary = ref<SessionSummary>({ published_count: 0, confirmed_count: 0, capacity: 0 })
const pagination = ref({
  sessions: { page: 1, pages: 1, count: 0 },
  attendance: { page: 1, pages: 1, count: 0 },
})
const currentPage = computed(() => {
  const tab = activeTab.value
  return tab === 'sessions' || tab === 'attendance' ? pagination.value[tab] : null
})

function formatRate(val: number | null): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  return `${(val * 100).toFixed(1)}%`
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', { hour12: false, timeZone: 'Asia/Shanghai' })
}

async function loadOptions() {
  if (optionsLoaded) return
  options.value = await api<typeof options.value>('/reports/options/')
  optionsLoaded = true
}

async function loadTab(tab: Tab, page?: number) {
  if (loading.value) return
  activeTab.value = tab
  errorMsg.value = ''
  if (loaded.has(tab) && page === undefined) return
  loaded.delete(tab)
  loading.value = true
  const qs = new URLSearchParams(appliedQuery)
  if (tab === 'sessions' || tab === 'attendance')
    qs.set('page', String(page ?? pagination.value[tab].page))
  const path = `/reports/${tab}/?${qs}`
  try {
    const results = await Promise.allSettled([loadOptions(), fetchRows(tab, path)])
    for (const result of results) {
      if (result.status === 'rejected') throw result.reason
    }
    loaded.add(tab)
  } catch (error) {
    errorMsg.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

async function fetchRows(tab: Tab, path: string) {
  switch (tab) {
    case 'sessions': {
      const data = await api<DetailPage<SessionReportItem> & { summary: SessionSummary }>(path)
      sessionRows.value = data.results
      summary.value = data.summary
      pagination.value.sessions = { page: data.page, pages: data.pages, count: data.count }
      break
    }
    case 'trainers':
      trainerRows.value = (await api<{ results: TrainerWorkloadItem[] }>(path)).results
      break
    case 'attendance': {
      const data = await api<DetailPage<AttendanceReportItem>>(path)
      attendanceRows.value = data.results
      pagination.value.attendance = { page: data.page, pages: data.pages, count: data.count }
      break
    }
    case 'rooms':
      roomRows.value = (await api<{ results: RoomRow[] }>(path)).results
      break
  }
}

const appliedPeriod = ref('')
function loadReports() {
  if (loading.value) return
  const qs = new URLSearchParams({ date_from: dateFrom.value, date_to: dateTo.value })
  if (serviceId.value) qs.set('service_id', serviceId.value)
  if (trainerId.value) qs.set('trainer_id', trainerId.value)
  appliedQuery = qs.toString()
  appliedPeriod.value = `${dateFrom.value} 至 ${dateTo.value}`
  pagination.value.sessions.page = 1
  pagination.value.attendance.page = 1
  loaded.clear()
  return loadTab(activeTab.value)
}

const sessionTotals = computed(() => {
  const { published_count, confirmed_count, capacity } = summary.value
  return [
    { label: '已发布场次', value: published_count },
    { label: '有效预约', value: confirmed_count },
    { label: '总名额使用率', value: formatRate(capacity ? confirmed_count / capacity : null) },
  ]
})
onMounted(loadReports)
</script>

<template>
  <section class="reports-page">
    <div class="reports-header">
      <div>
        <h1>运营报表</h1>
        <p>{{ appliedPeriod }} · 北京时间</p>
      </div>
    </div>
    <form class="report-filters" @submit.prevent="loadReports">
      <label>
        开始日期
        <input v-model="dateFrom" type="date" :max="dateTo" required />
      </label>
      <label>
        结束日期
        <input v-model="dateTo" type="date" :min="dateFrom" required />
      </label>
      <label>
        课程
        <select aria-label="课程" v-model="serviceId">
          <option value="">全部课程</option>
          <option v-for="s in options.services" :key="s.id" :value="String(s.id)">
            {{ s.name }}
          </option>
        </select>
      </label>
      <label>
        教练
        <select aria-label="教练" v-model="trainerId">
          <option value="">全部教练</option>
          <option v-for="t in options.trainers" :key="t.id" :value="String(t.id)">
            {{ t.name }}
          </option>
        </select>
      </label>
      <button class="btn-refresh" :disabled="loading">查询</button>
    </form>

    <p v-if="errorMsg" role="alert" class="error-banner">{{ errorMsg }}</p>

    <div class="tab-bar" role="group" aria-label="报表类型">
      <button
        v-for="(label, key) in tabs"
        :key="key"
        type="button"
        class="tab-btn"
        :disabled="loading"
        :aria-pressed="activeTab === key"
        @click="loadTab(key)"
      >
        {{ label }}
      </button>
    </div>
    <dl v-if="activeTab === 'sessions' && !loading && !errorMsg" class="metrics">
      <div v-for="item in sessionTotals" :key="item.label">
        <dt>{{ item.label }}</dt>
        <dd>{{ item.value }}</dd>
      </div>
    </dl>

    <div v-if="errorMsg" class="empty-tip">请调整条件后重新查询。</div>
    <div v-else-if="loading" role="status" class="empty-tip">正在加载报表数据...</div>

    <div v-else-if="activeTab === 'sessions'" class="table-wrap">
      <table v-if="sessionRows.length > 0" class="data-table">
        <thead>
          <tr>
            <th>开始时间</th>
            <th>课程</th>
            <th>教练</th>
            <th>场地</th>
            <th class="num">容量</th>
            <th class="num">有效预约</th>
            <th class="num">已取消</th>
            <th class="num">满座率</th>
            <th class="num">取消率</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in sessionRows" :key="row.session_id">
            <td>{{ formatDateTime(row.starts_at) }}</td>
            <td>{{ row.service_name ?? '—' }}</td>
            <td>{{ row.trainer_name ?? '—' }}</td>
            <td>{{ row.room_name ?? '—' }}</td>
            <td class="num">{{ row.capacity }}</td>
            <td class="num">{{ row.expected_count }}</td>
            <td class="num">{{ row.cancelled_count }}</td>
            <td class="num">{{ formatRate(row.fill_rate) }}</td>
            <td class="num">{{ formatRate(row.cancel_rate) }}</td>
            <td>{{ row.status === 'cancelled' ? '已取消' : '已发布' }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-tip">暂无课程统计数据</div>
    </div>

    <div v-else-if="activeTab === 'trainers'" class="table-wrap">
      <table v-if="trainerRows.length > 0" class="data-table">
        <thead>
          <tr>
            <th>教练</th>
            <th class="num">排课场次</th>
            <th class="num">计划课时 (h)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in trainerRows" :key="row.trainer_id">
            <td>{{ row.trainer_name }}</td>
            <td class="num">{{ row.session_count }}</td>
            <td class="num">{{ row.planned_hours.toFixed(2) }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-tip">暂无教练工作量数据</div>
    </div>

    <div v-else-if="activeTab === 'rooms'" class="table-wrap">
      <p class="room-note">
        使用率按营业时间内排课小时数除以营业小时数计算。未配置营业时间的场地显示“—”。
      </p>
      <table v-if="roomRows.length" class="data-table">
        <thead>
          <tr>
            <th>场地</th>
            <th class="num">排课小时</th>
            <th class="num">营业小时</th>
            <th class="num">使用率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in roomRows" :key="row.room_id">
            <td>{{ row.room_name }}</td>
            <td class="num">{{ row.scheduled_hours }}</td>
            <td class="num">{{ row.available_hours ?? '—' }}</td>
            <td class="num">
              <meter
                v-if="row.utilization !== null"
                :value="row.utilization"
                min="0"
                max="1"
                aria-label="场地使用率"
              ></meter>
              {{ formatRate(row.utilization) }}
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-tip">暂无场地</div>
    </div>

    <div v-else class="table-wrap">
      <table v-if="attendanceRows.length > 0" class="data-table">
        <thead>
          <tr>
            <th>开始时间</th>
            <th>课程</th>
            <th>场地</th>
            <th class="num">已签到</th>
            <th class="num">缺勤</th>
            <th class="num">未登记</th>
            <th class="num">已登记总数</th>
            <th class="num">出勤率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in attendanceRows" :key="row.session_id">
            <td>{{ formatDateTime(row.starts_at) }}</td>
            <td>{{ row.service_name ?? '—' }}</td>
            <td>{{ row.room_name }}</td>
            <td class="num">{{ row.attended_count }}</td>
            <td class="num">{{ row.absent_count }}</td>
            <td class="num">{{ row.unrecorded_count }}</td>
            <td class="num">{{ row.recorded_count }}</td>
            <td class="num">{{ formatRate(row.attendance_rate) }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-tip">暂无出勤统计数据</div>
    </div>
    <nav
      v-if="currentPage && currentPage.count && !loading && !errorMsg"
      class="pagination"
      aria-label="报表分页"
    >
      <span>
        共 {{ currentPage.count }} 条 · 第 {{ currentPage.page }} / {{ currentPage.pages }} 页
      </span>
      <button
        type="button"
        :disabled="currentPage.page === 1"
        @click="loadTab(activeTab, currentPage.page - 1)"
      >
        上一页
      </button>
      <button
        type="button"
        :disabled="currentPage.page === currentPage.pages"
        @click="loadTab(activeTab, currentPage.page + 1)"
      >
        下一页
      </button>
    </nav>
  </section>
</template>

<style scoped>
.pagination {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}
.pagination span {
  margin-right: auto;
  color: var(--muted);
  font-size: 14px;
}
.pagination button {
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--card);
  padding: 8px 12px;
  cursor: pointer;
}
.pagination button:disabled {
  opacity: 0.45;
  cursor: default;
}
.reports-page {
  display: grid;
  min-width: 0;
  gap: 18px;
}
.reports-header h1 {
  margin: 0;
  color: var(--forest);
  font-size: clamp(27px, 3vw, 40px);
  letter-spacing: -0.04em;
}
.reports-header p,
.room-note {
  color: var(--muted);
  font-size: 14px;
}
.reports-header p {
  margin: 6px 0 0;
  font-variant-numeric: tabular-nums;
}
.report-filters {
  display: flex;
  align-items: end;
  flex-wrap: wrap;
  gap: 12px;
  padding: 18px;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 14px;
}
.report-filters label {
  flex: 1 1 130px;
  display: grid;
  gap: 6px;
  color: var(--muted);
  font-size: 13px;
}
.report-filters input,
.report-filters select {
  min-width: 0;
  width: 100%;
  height: 40px;
  padding: 0 9px;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: var(--paper);
  color: var(--ink);
  font: inherit;
}
.btn-refresh,
.tab-btn {
  border-radius: 8px;
  border: 0;
  cursor: pointer;
  padding: 10px 16px;
  font: inherit;
}
.btn-refresh,
.tab-btn[aria-pressed='true'] {
  background: var(--forest);
  color: white;
}
.tab-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.tab-btn:not([aria-pressed='true']) {
  background: transparent;
  color: var(--muted);
}
.tab-btn:not([aria-pressed='true']):hover {
  background: var(--primary-weak);
}
.metrics {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin: 0;
}
.metrics div {
  padding: clamp(10px, 2vw, 22px);
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--card);
}
.metrics div:first-child {
  background: var(--forest);
  color: white;
}
.metrics dt {
  font-size: 13px;
}
.metrics dd {
  margin: 8px 0 0;
  font-size: clamp(21px, 3vw, 35px);
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}
.table-wrap {
  min-width: 0;
  overflow-x: auto;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  white-space: nowrap;
  font-size: 14px;
}
.data-table th,
.data-table td {
  padding: 12px;
  border-bottom: 1px solid var(--line);
  text-align: left;
}
.data-table th {
  background: var(--primary-weak);
  color: var(--forest);
}
.data-table tbody tr:hover {
  background: var(--paper);
}
.data-table .num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
meter {
  width: 55px;
  margin-right: 8px;
  accent-color: var(--forest);
}
.room-note {
  padding: 0 14px;
}
.empty-tip,
.error-banner {
  padding: 16px;
  border-radius: 8px;
  background: var(--card);
}
.error-banner {
  background: #fcebea;
  color: #842e2e;
  margin: 0;
}
@media (max-width: 640px) {
  .report-filters {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    padding: 12px;
  }
  .btn-refresh {
    grid-column: span 2;
  }
  .tab-bar {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
  .metrics {
    gap: 5px;
  }
}
</style>
