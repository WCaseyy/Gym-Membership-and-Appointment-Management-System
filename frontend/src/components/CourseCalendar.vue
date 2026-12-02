<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, errorMessage } from '../api'
import { dayKey } from '../format'
import AppIcon from './AppIcon.vue'

const props = defineProps<{ modelValue: string; kind: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const today = dayKey(new Date())
const month = ref((props.modelValue || today).slice(0, 7))
const counts = ref<Record<string, number>>({})
const error = ref('')
const retry = ref(0)
const monthStart = computed(() => new Date(month.value + '-01T00:00:00Z'))
function shiftMonth(amount: number) {
  const d = new Date(monthStart.value)
  d.setUTCMonth(d.getUTCMonth() + amount)
  month.value = d.toISOString().slice(0, 7)
}
const blanks = computed(() => (monthStart.value.getUTCDay() + 6) % 7)
const dates = computed(() => {
  const end = new Date(monthStart.value)
  end.setUTCMonth(end.getUTCMonth() + 1, 0)
  return Array.from({length: end.getUTCDate()}, (_, i) => month.value + '-' + String(i+1).padStart(2,'0'))
})
watch([month, () => props.kind, retry], async (_, __, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  counts.value = {}
  error.value = ''
  const query = new URLSearchParams({month: month.value + '-01'})
  if (props.kind) query.set('kind', props.kind)
  try {
    const result = await api<Record<string, number>>('/sessions/calendar/?' + query)
    if (active) counts.value = result
  } catch (e) { if (active) error.value = errorMessage(e) }
}, { immediate: true })
</script>

<template>
  <section class="course-calendar" aria-label="课程日历">
    <header><strong><AppIcon name="calendar" :size="18" />课程日历</strong>
      <button class="all-days" :aria-pressed="!modelValue" @click="emit('update:modelValue', '')">不限日期</button>
    </header>
    <div class="month-row">
      <button aria-label="上个月" :disabled="month <= today.slice(0,7)" @click="shiftMonth(-1)">‹</button>
      <b aria-live="polite">{{ month.slice(0,4) }} 年 {{ Number(month.slice(5)) }} 月</b>
      <button aria-label="下个月" @click="shiftMonth(1)">›</button>
    </div>
    <div class="month-grid">
      <span v-for="w in '一二三四五六日'" :key="w">{{ w }}</span>
      <i v-for="n in blanks" :key="'blank'+n"></i>
      <button v-for="d in dates" :key="d" :disabled="d < today" :aria-pressed="modelValue === d"
        :aria-current="d === today ? 'date' : undefined" :aria-label="d + (counts[d] ? '，' + counts[d] + ' 节课' : '')"
        @click="emit('update:modelValue', d)">
        {{ Number(d.slice(8)) }}<i v-if="counts[d]" class="class-dot"></i>
      </button>
    </div>
    <p v-if="error" role="alert">{{ error }} <button @click="retry++">重试</button></p>
    <p v-else><i class="class-dot"></i> 当天有课 <span>北京时间</span></p>
  </section>
</template>
