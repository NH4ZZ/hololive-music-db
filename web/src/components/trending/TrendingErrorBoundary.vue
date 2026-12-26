<script setup lang="ts">
import { onErrorCaptured, ref } from "vue";

const caughtMessage = ref<string | null>(null);
const retryKey = ref(0);

function handleRetry(): void {
  caughtMessage.value = null;
  retryKey.value += 1;
}

onErrorCaptured((err) => {
  caughtMessage.value =
    err instanceof Error && err.message
      ? err.message
      : "近期热度模块渲染异常，已自动隔离，不影响主站其他功能。";
  // 返回 false 严格阻断错误向 App 根组件冒泡
  return false;
});
</script>

<template>
  <div v-if="caughtMessage" class="trending-boundary-fallback" role="alert">
    <p class="trending-boundary-title">近期热度榜单暂时不可用</p>
    <p class="trending-boundary-desc">{{ caughtMessage }}</p>
    <button type="button" class="trending-boundary-btn" @click="handleRetry">重新加载</button>
  </div>
  <div v-else :key="retryKey">
    <slot />
  </div>
</template>

<style scoped>
.trending-boundary-fallback {
  margin: 24px auto;
  padding: 28px 20px;
  max-width: 540px;
  border-radius: 14px;
  border: 1px solid var(--border, rgba(148, 163, 184, 0.25));
  background: var(--surface, rgba(255, 255, 255, 0.72));
  text-align: center;
}

.trending-boundary-title {
  margin: 0 0 8px;
  font-size: 16px;
  font-weight: 700;
  color: var(--text, inherit);
}

.trending-boundary-desc {
  margin: 0 0 16px;
  font-size: 13px;
  color: var(--text-muted, #64748b);
  line-height: 1.5;
}

.trending-boundary-btn {
  padding: 7px 16px;
  border-radius: 999px;
  border: 1px solid var(--accent, #27c7ff);
  background: transparent;
  color: var(--accent, #27c7ff);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.trending-boundary-btn:hover {
  background: var(--accent, #27c7ff);
  color: #fff;
}
</style>
