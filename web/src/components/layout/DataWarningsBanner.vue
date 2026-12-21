<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useCatalogStore } from "@/stores/catalog";
import { useModerationStore } from "@/stores/moderation";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const dismissed = ref(false);

const allWarnings = computed<string[]>(() => {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const msg of [...catalog.warnings, ...moderation.repositoryWarnings]) {
    if (msg && !seen.has(msg)) {
      seen.add(msg);
      out.push(msg);
    }
  }
  return out;
});

// 当告警列表更新或触发重载时重置关闭态，避免后续新告警被旧状态吞掉
watch(
  () => [allWarnings.value, catalog.loading] as const,
  () => {
    dismissed.value = false;
  }
);
</script>

<template>
  <div
    v-if="!dismissed && allWarnings.length > 0"
    class="data-warnings-banner"
    role="status"
    aria-live="polite"
  >
    <div class="data-warnings-body">
      <strong>数据加载提示（{{ allWarnings.length }}）</strong>
      <ul>
        <li v-for="(msg, idx) in allWarnings" :key="idx">{{ msg }}</li>
      </ul>
    </div>
    <button
      type="button"
      class="data-warnings-close"
      aria-label="关闭提示"
      @click="dismissed = true"
    >
      ×
    </button>
  </div>
</template>

<style scoped>
.data-warnings-banner {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid rgba(245, 158, 11, 0.55);
  background: rgba(245, 158, 11, 0.08);
  font-size: 0.84rem;
}

.data-warnings-body ul {
  margin: 4px 0 0;
  padding-left: 18px;
}

.data-warnings-close {
  border: none;
  background: transparent;
  color: inherit;
  font-size: 1.1rem;
  line-height: 1;
  cursor: pointer;
  padding: 2px 6px;
}
</style>
