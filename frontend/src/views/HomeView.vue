<script setup lang="ts">
import { auth } from '../auth'
import AppIcon from '../components/AppIcon.vue'
import MotionArt from '../components/MotionArt.vue'
import CourseArt from '../components/CourseArt.vue'
const programs = [
  {
    title: '舒展身心',
    en: 'FLOW',
    theme: 'yoga',
    text: '跟随呼吸，找回身体的舒展与平衡。',
    kind: 'group',
  },
  {
    title: '积蓄力量',
    en: 'STRENGTH',
    theme: 'strength',
    text: '从每一次发力开始，练出扎实的力量。',
    kind: 'group',
  },
  {
    title: '专注于你',
    en: 'PERSONAL',
    theme: 'personal',
    text: '一对一训练，让每次练习更有方向。',
    kind: 'personal',
  },
]
</script>
<template>
  <div class="landing">
    <header class="landing-nav">
      <RouterLink to="/" class="brand">
        <span class="brand-mark">
          y
          <span>.</span>
        </span>
        <span>
          原力健身
          <small>YUANLI FITNESS</small>
        </span>
      </RouterLink>
      <nav aria-label="首页导航">
        <a href="#programs">训练方式</a>
        <RouterLink :to="auth.user ? '/classes' : '/login'" class="button button-dark">
          {{ auth.user ? '进入训练空间' : '会员登录' }}
          <AppIcon name="diagonal" :size="16" />
        </RouterLink>
      </nav>
    </header>
    <main id="main-content">
      <section class="home-hero">
        <div class="hero-copy">
          <div class="eyebrow">
            <span class="live-dot"></span>
            给运动，留一点时间
          </div>
          <!-- prettier-ignore -->
          <h1>动起来。<br />按<span class="highlight-word">你的节奏<svg viewBox="0 0 300 16" preserveAspectRatio="none" aria-hidden="true"><path d="M3 10Q150 0 295 10" /></svg></span>。</h1>
          <p>
            一节团课，一次专注的训练。
            <br />
            在原力，找到适合自己的运动日常。
          </p>
          <div class="hero-actions">
            <RouterLink :to="auth.user ? '/classes' : '/login'" class="button button-dark">
              开始我的训练
              <AppIcon name="diagonal" />
            </RouterLink>
            <a href="#programs" class="text-link">
              了解课程
              <AppIcon name="arrow" :size="17" />
            </a>
          </div>
          <div class="hero-foot">
            <span>团体课程</span>
            <i></i>
            <span>一对一私教</span>
            <i></i>
            <span>灵活预约</span>
          </div>
        </div>
        <div class="hero-visual">
          <MotionArt />
        </div>
      </section>
      <div class="principle-strip">
        <span>少一点犹豫，多一点行动。</span>
        <strong>
          MAKE ROOM FOR MOVEMENT
          <AppIcon name="diagonal" />
        </strong>
      </div>
      <section id="programs" class="programs-section">
        <div class="section-top">
          <div>
            <span class="eyebrow">01 / 找到你的训练</span>
            <h2>今天，想怎么动？</h2>
          </div>
          <p class="muted">从喜欢的方式开始。</p>
        </div>
        <div class="program-grid">
          <RouterLink
            v-for="item in programs"
            :key="item.en"
            :to="auth.user ? { path: '/classes', query: { kind: item.kind } } : '/login'"
            class="program-card"
          >
            <div class="program-art" :class="item.theme">
              <span>{{ item.en }}</span>
              <CourseArt :theme="item.theme" />
            </div>
            <div class="program-body">
              <h3>
                {{ item.title }}
                <AppIcon name="diagonal" />
              </h3>
              <p>{{ item.text }}</p>
            </div>
          </RouterLink>
        </div>
      </section>
      <section class="home-closing">
        <span class="eyebrow">YOUR TIME. YOUR PACE.</span>
        <h2>下一次训练，从这里开始。</h2>
        <RouterLink :to="auth.user ? '/classes' : '/login'" class="button button-lime">
          去选一节课
          <AppIcon name="arrow" />
        </RouterLink>
      </section>
    </main>
    <footer class="landing-footer">
      <span>原力健身 · YUANLI FITNESS</span>
      <span>把运动，放进日常。</span>
    </footer>
  </div>
</template>
