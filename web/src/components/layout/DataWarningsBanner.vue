<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useCatalogStore } from "@/stores/catalog";
import { useModerationStore } from "@/stores/moderation";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const dismissed = ref(false);

const allWarnings = computed(() =>
  [...new Set([...catalog.warnings, ...moderation.repositoryWarnings].filter(Boolean))]
);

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
      <ul>
        <li v-for="msg in allWarnings" :key="msg">{{ msg }}</li>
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
  margin: 0;
  padding: 0;
  list-style: none;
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
