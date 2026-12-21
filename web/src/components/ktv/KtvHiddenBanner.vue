<script setup lang="ts">
import { useKtvStore } from "@/stores/ktv";

const ktv = useKtvStore();
</script>

<template>
  <div
    v-if="ktv.userHiddenActiveCount > 0"
    id="ktvHiddenBanner"
    class="ktv-hidden-banner"
    role="status"
    aria-live="polite"
  >
    <span class="ktv-hidden-banner-text">
      已隐藏 <strong>{{ ktv.userHiddenActiveCount }}</strong> 条
    </span>
    <span class="ktv-hidden-banner-sep" aria-hidden="true">·</span>
    <button
      type="button"
      class="ktv-hidden-restore-btn"
      data-ktv-restore-hidden="1"
      @click="ktv.restoreAllUserHidden()"
    >
      恢复
    </button>
  </div>
</template>
