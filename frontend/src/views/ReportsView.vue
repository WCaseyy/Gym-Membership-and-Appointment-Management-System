<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, errorMessage } from '../api'
import type {
  AttendanceReportItem,
  SessionReportItem,
  TrainerWorkloadItem,
} from '../types'

const loading = ref(false)
const errorMsg = ref('')
const activeTab = ref<'sessions' | 'trainers' | 'attendance'>('sessions')

const sessionRows = ref<SessionReportItem[]>([])
const trainerRows = ref<TrainerWorkloadItem[]>([])
const attendanceRows = ref<AttendanceReportItem[]>([])

function formatRate(val: number | null): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  return `${(val * 100).toFixed(1)}%`
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', { hour12: false })
}

async function loadReports() {
  loading.value = true
  errorMsg.value = ''
  try {
    const [sessionsRes, trainersRes, attendanceRes] = await Promise.all([
      api<{ results: SessionReportItem[] }>('/reports/sessions/'),
      api<{ results: TrainerWorkloadItem[] }>('/reports/trainers/'),
      api<{ results: AttendanceReportItem[] }>('/reports/attendance/'),
    ])
    sessionRows.value = sessionsRes.results ?? []
    trainerRows.value = trainersRes.results ?? []
    attendanceRows.value = attendanceRes.results ?? []
  } catch (error) {
    errorMsg.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadReports()
})
</script>

<template>
  <section class="reports-page">
    <div class="reports-header">
      <div>
        <h1>数据统计报表</h1>
        <p>课程预约与满座率、教练课时工作量及场次出勤统计</p>
      </div>
      <button type="button" class="btn-refresh" :disabled="loading" @click="loadReports">
        {{ loading ? '加载中...' : '刷新数据' }}
      </button>
    </div>

    <p v-if="errorMsg" class="error-banner">{{ errorMsg }}</p>

    <div class="tab-bar">
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'sessions' }"
        @click="activeTab = 'sessions'"
      >
        课程统计
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'trainers' }"
        @click="activeTab = 'trainers'"
      >
        教练工作量
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'attendance' }"
        @click="activeTab = 'attendance'"
      >
        出勤统计
      </button>
    </div>

    <div v-if="loading" class="empty-tip">正在加载报表数据...</div>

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
            <td>{{ row.status }}</td>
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

    <div v-else class="table-wrap">
      <table v-if="attendanceRows.length > 0" class="data-table">
        <thead>
          <tr>
            <th>开始时间</th>
            <th>课程</th>
            <th class="num">已签到</th>
            <th class="num">缺勤</th>
            <th class="num">已登记总数</th>
            <th class="num">出勤率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in attendanceRows" :key="row.session_id">
            <td>{{ formatDateTime(row.starts_at) }}</td>
            <td>{{ row.service_name ?? '—' }}</td>
            <td class="num">{{ row.attended_count }}</td>
            <td class="num">{{ row.absent_count }}</td>
            <td class="num">{{ row.recorded_count }}</td>
            <td class="num">{{ formatRate(row.attendance_rate) }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-tip">暂无出勤统计数据</div>
    </div>
  </section>
</template>

<style scoped>
.reports-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.reports-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.reports-header h1 {
  margin: 0;
  font-size: 22px;
}
.reports-header p {
  margin: 4px 0 0;
  opacity: 0.75;
}
.btn-refresh {
  padding: 8px 14px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: #fff;
  cursor: pointer;
}
.btn-refresh:hover:not(:disabled) {
  background: #f9fafb;
}
.error-banner {
  margin: 0;
  padding: 10px 14px;
  border-radius: 6px;
  background: #fef2f2;
  color: #b91c1c;
  border: 1px solid #fecaca;
}
.tab-bar {
  display: flex;
  gap: 8px;
  border-bottom: 1px solid #e5e7eb;
  padding-bottom: 8px;
}
.tab-btn {
  padding: 6px 14px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
}
.tab-btn.active {
  background: #111827;
  color: #fff;
}
.table-wrap {
  overflow-x: auto;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fff;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
.data-table th,
.data-table td {
  padding: 10px 12px;
  border-bottom: 1px solid #f3f4f6;
  text-align: left;
}
.data-table th {
  background: #f9fafb;
  font-weight: 600;
}
.data-table .num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.empty-tip {
  padding: 28px;
  text-align: center;
  color: #6b7280;
}
</style>