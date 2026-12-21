<script setup lang="ts">
import { ref, watch } from "vue";
import { useCatalogStore } from "@/stores/catalog";

const catalog = useCatalogStore();
const dismissed = ref(false);

// 当告警列表更新或触发重载时重置关闭态，避免后续新告警被旧状态吞掉
watch(
  () => [catalog.warnings, catalog.loading] as const,
  () => {
    dismissed.value = false;
  }
);
</script>

<template>
  <div
    v-if="!dismissed && catalog.warnings.length > 0"
    class="data-warnings-banner"
    role="status"
    aria-live="polite"
  >
    <div class="data-warnings-body">
      <strong>数据加载提示（{{ catalog.warnings.length }}）</strong>
      <ul>
        <li v-for="(msg, idx) in catalog.warnings" :key="idx">{{ msg }}</li>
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
