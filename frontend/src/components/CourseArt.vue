<script setup lang="ts">
defineProps<{ theme: string }>()
</script>
<template>
  <svg class="course-illustration" viewBox="0 0 400 210" fill="none" aria-hidden="true">
    <g class="poster-grid" stroke="currentColor" stroke-opacity=".09">
      <path d="M0 52h400M0 105h400M0 158h400M80 0v210M160 0v210M240 0v210M320 0v210" />
    </g>
    <g v-if="theme === 'yoga'" class="poster-object">
      <ellipse cx="245" cy="168" rx="105" ry="15" fill="currentColor" opacity=".08" />
      <g stroke="currentColor" stroke-width="2">
        <ellipse cx="248" cy="110" rx="79" ry="35" transform="rotate(-35 248 110)" />
        <ellipse cx="248" cy="110" rx="79" ry="35" transform="rotate(35 248 110)" />
        <ellipse cx="248" cy="110" rx="79" ry="35" transform="rotate(90 248 110)" />
      </g>
      <circle cx="248" cy="110" r="17" fill="currentColor" />
    </g>
    <g
      v-else-if="theme === 'strength' || theme === 'personal'"
      class="poster-object"
      transform="rotate(-28 255 109)"
    >
      <ellipse cx="245" cy="182" rx="96" ry="9" fill="currentColor" opacity=".08" />
      <rect x="181" y="96" width="145" height="24" rx="12" fill="currentColor" opacity=".7" />
      <rect x="172" y="61" width="34" height="94" rx="13" fill="currentColor" />
      <rect x="154" y="77" width="20" height="63" rx="8" fill="currentColor" opacity=".7" />
      <rect x="302" y="61" width="34" height="94" rx="13" fill="currentColor" />
      <rect x="336" y="77" width="20" height="63" rx="8" fill="currentColor" opacity=".7" />
      <path
        d="M182 72v67M312 72v67"
        stroke="white"
        stroke-opacity=".3"
        stroke-width="3"
        stroke-linecap="round"
      />
    </g>
    <g v-else class="poster-object" stroke="currentColor" stroke-width="14">
      <circle cx="258" cy="104" r="60" stroke-opacity=".15" />
      <path d="M258 44a60 60 0 0 1 60 60" stroke-linecap="round" />
      <path
        d="m265 68-34 43h30l-16 31"
        stroke-width="7"
        stroke-linejoin="round"
        stroke-linecap="round"
      />
      <path d="M164 75h34m-49 29h35m-20 29h34" stroke-width="2" stroke-opacity=".4" />
    </g>
  </svg>
</template>
