<script setup lang="ts">
import { computed } from 'vue'
import type { Session } from '../types'
import { dateText, timeText } from '../format'
import AppIcon from './AppIcon.vue'
import CourseArt from './CourseArt.vue'

const props = defineProps<{ session: Session; busy?: boolean; canBook: boolean; rescheduling?: boolean }>()
defineEmits<{ book: [session: Session] }>()
const theme = computed(() =>
  props.session.service.kind === 'personal'
    ? 'personal'
    : props.session.service.name.includes('瑜伽')
      ? 'yoga'
      : props.session.service.name.includes('力量')
        ? 'strength'
        : 'cardio',
)
const label = computed(
  () =>
    ({ personal: 'PERSONAL', yoga: 'FLOW', strength: 'STRENGTH', cardio: 'ENERGY' })[theme.value],
)
const minutes = computed(() =>
  Math.round(
    (new Date(props.session.ends_at).getTime() - new Date(props.session.starts_at).getTime()) /
      60000,
  ),
)
const filled = computed(() =>
  Math.min(100, Math.max(0, (props.session.confirmed_count / props.session.capacity) * 100)),
)
</script>
<template>
  <article class="session-card" :data-session-id="session.id">
    <div class="card-art" :class="theme">
      <span class="art-label" aria-hidden="true">{{ label }}</span>
      <CourseArt :theme="theme" />
      <span class="duration-badge">
        <AppIcon name="clock" :size="13" />
        {{ minutes }} 分钟
      </span>
      <span class="art-subtitle">
        {{ session.service.kind === 'personal' ? '一对一 · 专注提升' : '一起练 · 更有动力' }}
      </span>
    </div>
    <div class="card-body">
      <div class="card-meta">
        <span class="kind-tag">
          {{ session.service.kind === 'personal' ? '私教训练' : '团体课程' }}
        </span>
        <span>{{ session.service.level }}</span>
      </div>
      <h3>{{ session.service.name }}</h3>
      <p class="card-description">{{ session.service.description }}</p>
      <div class="session-detail">
        <AppIcon name="calendar" :size="16" />
        <span>
          {{ dateText(session.starts_at) }}
          <strong>{{ timeText(session.starts_at) }} – {{ timeText(session.ends_at) }}</strong>
        </span>
      </div>
      <div class="session-detail">
        <AppIcon name="user" :size="16" />
        <span>
          {{ session.trainer_name }}
          <span class="detail-divider">/</span>
          {{ session.room_name }}
        </span>
      </div>
      <div class="card-bottom">
        <div class="spots" :class="{ full: !session.remaining }">
          <span>{{ session.remaining ? '余 ' + session.remaining + ' 位' : '本场已满' }}</span>
          <div class="capacity-track" aria-hidden="true">
            <i :style="{ width: filled + '%' }"></i>
          </div>
        </div>
        <el-button
          :type="session.my_booking_id ? 'default' : 'primary'"
          :disabled="Boolean(session.my_booking_id) || !session.remaining || !canBook"
          :loading="busy"
          @click="$emit('book', session)"
        >
          {{
            session.my_booking_id
              ? '已预约'
              : !canBook
                ? '仅会员可约'
                : !session.remaining
                  ? '已满员'
                  : rescheduling ? '改到此场' : '预约课程'
          }}
          <AppIcon
            v-if="!session.my_booking_id && session.remaining && canBook"
            name="diagonal"
            :size="15"
          />
          <AppIcon v-else-if="session.my_booking_id" name="check" :size="15" />
        </el-button>
      </div>
    </div>
  </article>
</template>
