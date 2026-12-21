<script setup lang="ts">
import { computed } from "vue";
import { serializeKtvOverridesJson } from "@/domain/ktv/visibility";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import { useUiStore } from "@/stores/ui";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ktv = useKtvStore();
const ui = useUiStore();

const stagedCount = computed(() => moderation.adminStagedRejected.length);
const lastStaged = computed(() =>
  stagedCount.value > 0 ? moderation.adminStagedRejected[stagedCount.value - 1] ?? "" : ""
);
const mergedPayload = computed(() => moderation.buildExportPayload());
const mergedCount = computed(() => mergedPayload.value.rejected_bvids.length);
const caps = computed(() => moderation.capabilities);
const editOverridesUrl = computed(() => moderation.editOverridesUrl);
const statPrefix = computed(() => (caps.value.realtime ? "已同步剔除" : "暂存剔除"));

const overridesMissing = computed(() => catalog.loaded && !catalog.overridesLoaded);

function exportOverridesJson(): void {
  const payload = moderation.buildExportPayload();
  const text = serializeKtvOverridesJson(payload);
  const blob = new Blob([text], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "ktv_overrides.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  const suffix = overridesMissing.value ? "；注意远端覆写表未加载，仅含本地暂存" : "";
  ui.showToast(`已导出 ktv_overrides.json（含 ${payload.rejected_bvids.length} 条 rejected_bvids${suffix}）`);
}

async function copyRejectedBvids(): Promise<void> {
  const payload = moderation.buildExportPayload();
  const text = JSON.stringify(payload.rejected_bvids, null, 2);
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    const suffix = overridesMissing.value ? "（远端覆写表未加载，仅含本地暂存）" : "";
    ui.showToast(`已复制 ${payload.rejected_bvids.length} 条 rejected_bvids${suffix}`);
  } catch {
    ui.showToast("复制失败，请使用「导出 ktv_overrides.json」");
  }
}

function exitAdminMode(): void {
  moderation.toggleAdminMode(false);
  ui.showToast("已退出站长管理模式");
}
</script>

<template>
  <Teleport to="body">
    <aside
      v-if="moderation.adminMode"
      id="ktvAdminDock"
      class="ktv-admin-dock"
      aria-label="KTV 站长管理悬浮条"
    >
      <div class="ktv-admin-dock-head">
        <span class="ktv-admin-badge" :title="caps.modeLabel">站长模式</span>
        <span class="ktv-admin-stat">
          {{ statPrefix }} <strong>{{ stagedCount }}</strong> 条<template v-if="mergedCount > stagedCount"> · 合计 {{ mergedCount }}</template>
        </span>
        <button
          type="button"
          class="ktv-admin-close"
          data-ktv-admin-toggle="0"
          title="退出站长模式 (Ctrl+Shift+M)"
          aria-label="退出站长管理模式"
          @click="exitAdminMode"
        >
          ×
        </button>
      </div>

      <div v-if="overridesMissing" class="ktv-admin-warn" role="alert">
        <template v-if="caps.canExportFile">
          远端 <code>data/ktv_overrides.json</code> 未加载，导出仅包含当前本地暂存项，请先核对后再覆盖仓库文件。
        </template>
        <template v-else>
          远端 <code>data/ktv_overrides.json</code> 基线未加载，当前仅展示增量剔除状态。
        </template>
      </div>

      <div class="ktv-admin-dock-actions">
        <button
          type="button"
          class="ktv-admin-btn"
          data-ktv-admin-undo="1"
          :disabled="stagedCount === 0"
          :title="lastStaged ? `撤销 ${lastStaged}` : '暂无可撤销项'"
          @click="ktv.undoLastAdminReject()"
        >
          撤销上一条
        </button>
        <button
          v-if="caps.canExportFile"
          type="button"
          class="ktv-admin-btn is-primary"
          data-ktv-admin-export="1"
          @click="exportOverridesJson"
        >
          导出 ktv_overrides.json
        </button>
        <button
          v-if="caps.canExportFile"
          type="button"
          class="ktv-admin-btn"
          data-ktv-admin-copy="1"
          @click="copyRejectedBvids"
        >
          复制 rejected_bvids
        </button>
        <a
          v-if="editOverridesUrl"
          class="ktv-admin-btn is-link"
          :href="editOverridesUrl"
          target="_blank"
          rel="noopener noreferrer"
        >
          GitHub 编辑页
        </a>
      </div>
    </aside>
  </Teleport>
</template>

<style scoped>
.ktv-admin-warn {
  margin: 0 0 8px;
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.45;
  background: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.4);
  color: inherit;
}
</style>
