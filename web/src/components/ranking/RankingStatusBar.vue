<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue";
import { useRankingStore } from "@/stores/ranking";

const ranking = useRankingStore();
const copied = ref(false);
const copyTimer = ref<ReturnType<typeof setTimeout> | null>(null);

function clearCopyTimer(): void {
  if (copyTimer.value !== null) {
    clearTimeout(copyTimer.value);
    copyTimer.value = null;
  }
}

async function copyMarkdown(): Promise<void> {
  const text = ranking.buildMarkdownExport();
  if (!text) return;

  const markDone = () => {
    clearCopyTimer();
    copied.value = true;
    copyTimer.value = setTimeout(() => {
      copied.value = false;
      copyTimer.value = null;
    }, 1600);
  };

  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      markDone();
      return;
    }
  } catch {
    // 回退至 textarea 复制
  }

  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try {
    document.execCommand("copy");
  } catch {
    // ignore
  }
  ta.remove();
  markDone();
}

function downloadCsv(): void {
  const { content, filename } = ranking.buildCsvExport();
  if (!content) return;
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

onBeforeUnmount(clearCopyTimer);
</script>

<template>
  <div id="rankingStatusBar" class="status-strip" :class="{ hidden: !ranking.hasActiveFilter }">
    <span id="rankingSummary" class="chart-count-summary">{{ ranking.summaryText }}</span>
    <div class="status-strip-actions">
      <button
        id="exportMdBtn"
        class="status-action-btn"
        type="button"
        title="复制当前列表为 Markdown 歌单"
        @click="copyMarkdown"
      >
        {{ copied ? "已复制" : "复制清单" }}
      </button>
      <button
        id="exportCsvBtn"
        class="status-action-btn"
        type="button"
        title="导出当前列表为 CSV 文件"
        @click="downloadCsv"
      >
        导出 CSV
      </button>
      <button id="quickResetBtn" class="link-reset-btn" type="button" @click="ranking.resetFilters()">
        重置
      </button>
    </div>
  </div>
</template>
