<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api'
import { dateText, timeText } from '../format'
import type { AttendanceRecord, AttendanceStatus, SessionRoster } from '../types'

const props = defineProps<{ id: string }>()

const data = ref<SessionRoster | null>(null)
const loading = ref(true)
const error = ref('')
const pending = ref<number | null>(null)

const notStarted = computed(
  () => !!data.value && new Date(data.value.starts_at).getTime() > Date.now(),
)
const cancelled = computed(() => data.value?.session_status === 'cancelled')

const statusText = (s: AttendanceStatus) =>
  ({ unrecorded: '未登记', attended: '已出勤', absent: '缺席' })[s]
const statusClass = (s: AttendanceStatus) =>
  ({ unrecorded: '', attended: 'is-ok', absent: 'is-absent' })[s]

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api<SessionRoster>(`/attendance/sessions/${props.id}/roster/`)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

function canRegister(item: { is_valid: boolean; attendance_status: AttendanceStatus }) {
  return !cancelled.value && !notStarted.value && item.is_valid && item.attendance_status === 'unrecorded'
}
function canCorrect(item: { is_valid: boolean; attendance_status: AttendanceStatus }) {
  return !cancelled.value && !notStarted.value && item.is_valid && item.attendance_status !== 'unrecorded'
}

async function record(item: { booking_id: number }, status: 'attended' | 'absent') {
  pending.value = item.booking_id
  try {
    const result = await api<AttendanceRecord>(
      `/attendance/sessions/${props.id}/attendance/`,
      { method: 'POST', body: JSON.stringify({ booking_id: item.booking_id, status }) },
    )
    ElMessage.success(`已登记为「${statusText(result.status)}」。`)
    await load()
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    pending.value = null
  }
}

async function correct(item: { booking_id: number }, status: 'attended' | 'absent') {
  pending.value = item.booking_id
  try {
    await api<AttendanceRecord>(
      `/attendance/sessions/${props.id}/attendance/${item.booking_id}/correct/`,
      { method: 'POST', body: JSON.stringify({ status }) },
    )
    ElMessage.success('出勤记录已更正。')
    await load()
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    pending.value = null
  }
}

onMounted(load)
</script>

<template>
  <section class="page-heading">
    <div>
      <span class="eyebrow">SESSION ROSTER</span>
      <h1>
        预约名单
        <span class="greeting-dot">.</span>
      </h1>
      <p v-if="data">
        {{ dateText(data.starts_at) }} {{ timeText(data.starts_at) }} 开课
        <span class="roster-chip" :class="data.session_status === 'cancelled' ? 'is-cancelled' : 'is-ok'">
          {{ data.session_status === 'cancelled' ? '已取消' : '已发布' }}
        </span>
      </p>
    </div>
    <RouterLink to="/coach/sessions" class="button button-dark">返回工作台</RouterLink>
  </section>

  <div v-if="cancelled" class="roster-banner roster-banner-error">该场次已取消，不能登记出勤。</div>
  <div v-else-if="notStarted" class="roster-banner roster-banner-info">
    课程尚未开始（{{ data ? timeText(data.starts_at) : '' }} 开课），开课后才能登记。
  </div>

  <div v-if="loading" class="roster-loading">加载中…</div>
  <div v-else-if="error" class="roster-banner roster-banner-error">{{ error }}</div>
  <div v-else class="roster-card">
    <div v-if="!data?.roster.length" class="coach-loading">这节课还没有预约记录。</div>
    <div v-else class="roster-scroll"><table>
      <thead>
        <tr>
          <th>会员</th>
          <th>预约状态</th>
          <th>出勤状态</th>
          <th class="roster-actions">操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in data?.roster ?? []" :key="item.booking_id">
          <td>{{ item.member_name }}</td>
          <td>
            <span class="roster-chip" :class="item.is_valid ? 'is-ok' : 'is-cancelled'">
              {{ item.is_valid ? '有效' : '已取消' }}
            </span>
          </td>
          <td>
            <span class="roster-chip" :class="statusClass(item.attendance_status)">
              {{ statusText(item.attendance_status) }}
            </span>
          </td>
          <td class="roster-actions">
            <template v-if="canRegister(item)">
              <button
                class="roster-btn roster-btn-green"
                :disabled="pending === item.booking_id"
                @click="record(item, 'attended')"
              >
                出勤
              </button>
              <button
                class="roster-btn"
                :disabled="pending === item.booking_id"
                @click="record(item, 'absent')"
              >
                缺席
              </button>
            </template>
            <template v-else-if="canCorrect(item)">
              <button
                v-if="item.attendance_status === 'attended'"
                class="roster-btn"
                :disabled="pending === item.booking_id"
                @click="correct(item, 'absent')"
              >
                更正为缺席
              </button>
              <button
                v-else
                class="roster-btn roster-btn-green"
                :disabled="pending === item.booking_id"
                @click="correct(item, 'attended')"
              >
                更正为出勤
              </button>
            </template>
            <span v-else class="roster-muted">—</span>
          </td>
        </tr>
      </tbody>
    </table></div>
    <div v-if="data?.roster.length" class="roster-footnote">
      未登记不会自动算缺席；已取消的预约不能登记。重复提交只会保留一条记录。
    </div>
  </div>
</template>

<style scoped>
.roster-chip {
  display: inline-block;
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--gray-chip, #eef0f3);
  color: var(--muted, #8a919f);
}
.roster-chip.is-ok {
  background: var(--green-weak, #e8f7ee);
  color: var(--green, #16a34a);
}
.roster-chip.is-cancelled {
  background: var(--red-weak, #fdeaea);
  color: var(--red, #dc2626);
}
.roster-chip.is-absent {
  background: var(--orange-weak, #fdf3e3);
  color: var(--orange, #d97706);
}
.roster-banner {
  border-radius: 12px;
  padding: 12px 16px;
  margin-bottom: 12px;
  font-size: 14px;
}
.roster-banner-error {
  background: var(--red-weak, #fdeaea);
  color: var(--red, #dc2626);
}
.roster-banner-info {
  background: var(--primary-weak, #eaf1ff);
  color: var(--primary, #3370ff);
}
.roster-loading {
  padding: 48px 0;
  text-align: center;
  color: var(--muted, #8a919f);
}
.roster-card {
  background: var(--card, #fff);
  border: 1px solid var(--border, #e4e7ec);
  border-radius: 14px;
  padding: 8px 20px 14px;
}
.roster-card table {
  width: 100%;
  border-collapse: collapse;
}
.roster-card th,
.roster-card td {
  text-align: left;
  padding: 12px 8px;
  border-bottom: 1px solid var(--border, #e4e7ec);
}
.roster-card th {
  color: var(--muted, #8a919f);
  font-weight: 500;
  font-size: 13px;
}
.roster-card tr:last-child td {
  border-bottom: none;
}
.roster-actions {
  white-space: nowrap;
}
.roster-btn {
  border: 1px solid var(--border, #e4e7ec);
  background: #fff;
  border-radius: 8px;
  padding: 5px 14px;
  font-size: 13px;
  cursor: pointer;
  margin-right: 8px;
}
.roster-btn:hover {
  border-color: var(--primary, #3370ff);
  color: var(--primary, #3370ff);
}
.roster-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.roster-btn-green {
  background: var(--green, #16a34a);
  border-color: var(--green, #16a34a);
  color: #fff;
}
.roster-btn-green:hover {
  opacity: 0.9;
  color: #fff;
}
.roster-muted {
  color: var(--muted, #8a919f);
}
.roster-footnote {
  margin-top: 12px;
  color: var(--muted, #8a919f);
  font-size: 12px;
}
</style>
