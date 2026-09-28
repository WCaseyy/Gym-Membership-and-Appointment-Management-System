<script setup lang="ts">
withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
</script>
<template>
  <div class="motion-art" :class="{ compact }" aria-hidden="true">
    <div class="motion-grid"></div>
    <div class="orbit-track track-one motion-animated"></div>
    <div class="orbit-track track-two motion-animated"></div>
    <div class="kinetic-object motion-animated">
      <div
        v-for="i in 9"
        :key="i"
        class="kinetic-ring motion-animated"
        :style="{ '--ring': i }"
      ></div>
    </div>
    <span class="art-coordinate">YUANLI / TRAINING CLUB</span>
    <span class="art-plus plus-one">+</span>
    <span class="art-plus plus-two">+</span>
    <span class="motion-caption">
      FIND YOUR
      <br />
      <b>OWN PACE.</b>
    </span>
    <div class="motion-sticker">
      <span>原力</span>
      <span>IN MOTION ↗</span>
    </div>
  </div>
</template>
