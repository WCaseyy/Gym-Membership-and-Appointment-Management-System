<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api, errorMessage } from '../api'
import type { Membership, Page } from '../types'

const records = ref<Membership[]>([])
const page = ref(1)
const count = ref(0)
const loading = ref(true)
const error = ref('')
const labels = { current: '当前有效', future: '尚未生效', expired: '已过期', revoked: '已撤销' }
const stamp = (value: string) =>
  new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(value))
let generation = 0
async function load() {
  const current = ++generation
  loading.value = true
  error.value = ''
  try {
    const data = await api<Page<Membership>>(`/memberships/?page=${page.value}`)
    if (current === generation) {
      records.value = data.results
      count.value = data.count
    }
  } catch (e) {
    if (current === generation) error.value = errorMessage(e)
  } finally {
    if (current === generation) loading.value = false
  }
}
watch(page, load)
onMounted(load)
</script>

<template>
  <section class="page-heading">
    <div>
      <span class="eyebrow">YOUR MEMBERSHIP</span>
      <h1>
        我的会员资格
        <span class="greeting-dot">.</span>
      </h1>
      <p>查看套餐权益、有效期与每一次资格变更。</p>
    </div>
    <RouterLink to="/classes" class="button button-dark">探索课程 ↗</RouterLink>
  </section>
  <section class="booking-intro">
    <div>
      <strong>选好课程，也留意权益有效期。</strong>
      <p>预约资格按整节课的时间判断，套餐需包含对应服务。开通、续期请联系管理员。</p>
    </div>
  </section>
  <section class="booking-panel membership-panel">
    <div class="section-top">
      <h2>
        套餐与历史
        <span class="count-badge">{{ count }}</span>
      </h2>
      <el-button @click="load" :loading="loading">刷新</el-button>
    </div>
    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false">
      <el-button text @click="load">重新加载</el-button>
    </el-alert>
    <el-skeleton v-else-if="loading" :rows="6" animated />
    <el-empty v-else-if="!records.length" description="暂无会员资格，请联系管理员开通套餐。" />
    <div v-else class="membership-list">
      <article
        v-for="item in records"
        :key="item.id"
        class="membership-card"
        :data-membership-id="item.id"
      >
        <div class="membership-title">
          <div>
            <small>资格 #{{ item.id }} · {{ item.plan.duration_days }} 天套餐</small>
            <h3>{{ item.plan.name }}</h3>
          </div>
          <span class="membership-status" :class="item.effective_status">
            {{ labels[item.effective_status] }}
          </span>
        </div>
        <p v-if="item.plan.description">{{ item.plan.description }}</p>
        <dl class="membership-period">
          <div>
            <dt>开始时间</dt>
            <dd>{{ stamp(item.starts_at) }}</dd>
          </div>
          <div>
            <dt>结束时间</dt>
            <dd>{{ stamp(item.ends_at) }}</dd>
          </div>
        </dl>
        <div class="membership-services" aria-label="包含服务">
          <span v-for="service in item.plan.services" :key="service.id">{{ service.name }}</span>
        </div>
        <p v-if="item.effective_status === 'expired'" class="membership-hint">
          此资格已过期，请查看其他有效资格或联系管理员续期。
        </p>
        <p v-if="item.effective_status === 'future'" class="membership-hint">
          此资格尚未生效，可用于预约有效期内且包含的课程。
        </p>
        <p v-if="item.revoked_at" class="membership-hint">
          于 {{ stamp(item.revoked_at) }} 撤销：{{ item.revocation_reason }}
        </p>
        <p v-if="item.renewed_from" class="membership-hint">
          续期自资格 #{{ item.renewed_from }}，原记录保留。
        </p>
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

<style scoped>
.membership-panel {
  min-width: 0;
}
.membership-list {
  display: grid;
  gap: 18px;
}
.membership-card {
  padding: 24px;
  border: 1px solid #deded4;
  border-radius: 16px;
  background: #fffefa;
}
.membership-title {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.membership-title h3 {
  margin: 8px 0;
  font-size: 21px;
}
.membership-title small,
dt {
  color: #6c7066;
  font-size: 12px;
}
.membership-card p {
  color: #64685f;
  line-height: 1.7;
}
.membership-status {
  white-space: nowrap;
  border-radius: 20px;
  padding: 7px 12px;
  font-size: 13px;
  background: #efefe9;
  color: #575d51;
}
.membership-status.current {
  background: #e4edcd;
  color: #385218;
}
.membership-status.future {
  background: #e6eef6;
  color: #315275;
}
.membership-status.revoked {
  background: #f7e4df;
  color: #883f32;
}
.membership-period {
  display: flex;
  gap: 36px;
  flex-wrap: wrap;
  margin: 20px 0;
}
dd {
  margin: 5px 0 0;
  font-size: 15px;
}
.membership-services {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.membership-services span {
  font-size: 13px;
  padding: 6px 11px;
  background: #f0f1e7;
  border-radius: 6px;
}
.membership-hint {
  font-size: 13px;
  margin-bottom: 0;
}
@media (max-width: 600px) {
  .membership-card {
    padding: 16px;
  }
  .membership-period {
    gap: 14px;
    flex-direction: column;
  }
}
</style>
