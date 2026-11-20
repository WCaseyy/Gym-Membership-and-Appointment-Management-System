<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, errorMessage } from '../api'
import { auth } from '../auth'
import { dateText, timeText } from '../format'
import type { Booking, Page } from '../types'

const isTrainer = computed(() => auth.user?.role === 'trainer')
const bookings = ref<Booking[]>([])
const count = ref(0)
const page = ref(1)
const status = ref('')
const loading = ref(true)
const error = ref('')
const pending = ref<number | null>(null)
let generation = 0
async function load() {
  const current = ++generation
  loading.value = true
  error.value = ''
  const endpoint = isTrainer.value ? '/bookings/coach/' : '/bookings/'
  try {
    const result = await api<Page<Booking>>(`${endpoint}?page=${page.value}&status=${status.value}`)
    if (current === generation) {
      bookings.value = result.results
      count.value = result.count
    }
  } catch (e) {
    if (current === generation) error.value = errorMessage(e)
  } finally {
    if (current === generation) loading.value = false
  }
}
watch(status, () => {
  if (page.value === 1) void load()
  else page.value = 1
})
watch(page, load)
onMounted(load)
const started = (b: Booking) => new Date(b.session.starts_at).getTime() <= Date.now()
async function cancel(booking: Booking) {
  try {
    await ElMessageBox.confirm(
      '取消后将释放名额。开课前若仍有余位，你可以重新预约。',
      `取消「${booking.session.service.name}」？`,
      { confirmButtonText: '确认取消', cancelButtonText: '保留预约', type: 'warning' },
    )
  } catch {
    return
  }
  pending.value = booking.id
  try {
    await api(`/bookings/${booking.id}/cancel/`, { method: 'POST' })
    ElMessage.success('预约已取消。')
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
      <span class="eyebrow">{{ isTrainer ? 'YOUR CLASS SCHEDULE' : 'YOUR TRAINING PLAN' }}</span>
      <h1>
        我的预约
        <span class="greeting-dot">.</span>
      </h1>
      <p>{{ isTrainer ? '看看今天，谁和你一起训练。' : '每一次训练，都值得好好安排。' }}</p>
    </div>
    <RouterLink v-if="!isTrainer" to="/classes" class="button button-dark">
      预约下一节课
      <AppIcon name="diagonal" :size="17" />
    </RouterLink>
  </section>
  <section class="booking-intro">
    <span class="intro-symbol"><AppIcon name="clock" :size="25" /></span>
    <div>
      <strong>{{ isTrainer ? '学员预约，一目了然。' : '留好时间，轻松赴约。' }}</strong>
      <p>
        {{
          isTrainer
            ? '这里是你所带课程的学员预约记录。'
            : '建议提前到场。如计划有变，可在开课前取消预约。'
        }}
      </p>
    </div>
    <span class="intro-label">SEE YOU IN CLASS ↗</span>
  </section>
  <section class="booking-panel">
    <div class="section-top">
      <h2>
        预约记录
        <span class="count-badge">{{ count }}</span>
      </h2>
      <div class="kind-tabs" role="group" aria-label="预约状态">
        <button
          v-for="item in [
            { key: '', label: '全部记录' },
            { key: 'confirmed', label: '已预约' },
            { key: 'cancelled', label: '已取消' },
          ]"
          :key="item.key"
          :class="{ active: status === item.key }"
          :aria-pressed="status === item.key"
          @click="status = item.key"
        >
          {{ item.label }}
        </button>
      </div>
    </div>
    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false">
      <el-button text @click="load">重新加载</el-button>
    </el-alert>
    <el-skeleton v-else-if="loading" :rows="6" animated />
    <el-empty
      v-else-if="!bookings.length"
      :description="isTrainer ? '暂无学员预约你的课程。' : '暂无相关预约，去选一节喜欢的课吧。'"
    >
      <RouterLink v-if="!isTrainer" to="/classes">
        <el-button type="primary">探索课程</el-button>
      </RouterLink>
    </el-empty>
    <div v-else class="booking-list">
      <article
        v-for="booking in bookings"
        :key="booking.id"
        class="booking-row"
        :data-booking-id="booking.id"
      >
        <div class="booking-date">
          <strong>{{ timeText(booking.session.starts_at) }}</strong>
          <span>{{ dateText(booking.session.starts_at) }}</span>
        </div>
        <div class="booking-info">
          <div>
            <h3>{{ booking.session.service.name }}</h3>
            <span class="kind-tag">
              {{ booking.session.service.kind === 'personal' ? '私教' : '团课' }}
            </span>
          </div>
          <p>
            <template v-if="isTrainer">
              学员：{{ booking.member_name }} · {{ booking.session.room_name }} · 至
              {{ timeText(booking.session.ends_at) }}
            </template>
            <template v-else>
              {{ booking.session.trainer_name }} · {{ booking.session.room_name }} · 至
              {{ timeText(booking.session.ends_at) }}
            </template>
          </p>
          <small>预约编号 #{{ booking.id }}</small>
        </div>
        <div class="booking-state">
          <span class="status-pill" :class="{ cancelled: booking.status === 'cancelled' }">
            {{
              booking.status === 'cancelled'
                ? '已取消'
                : started(booking)
                  ? '已预约 · 已开课'
                  : isTrainer
                    ? '学员已预约'
                    : '已预约'
            }}
          </span>
          <el-button
            v-if="!isTrainer && booking.status === 'confirmed' && !started(booking)"
            :loading="pending === booking.id"
            @click="cancel(booking)"
          >
            取消预约
          </el-button>
        </div>
      </article>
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
