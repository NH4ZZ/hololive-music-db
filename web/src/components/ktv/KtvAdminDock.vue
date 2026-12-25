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

const stagedRejectCount = computed(() => moderation.adminStagedRejected.length);
const stagedApproveCount = computed(() => moderation.adminStagedApproved.length);
const totalStagedCount = computed(() => stagedRejectCount.value + stagedApproveCount.value);
const lastActionTitle = computed(() => {
  const last = moderation.adminActionHistory[moderation.adminActionHistory.length - 1];
  if (last) {
    return last.kind === "approve" ? `撤销通过 ${last.bvid}` : `撤销剔除 ${last.bvid}`;
  }
  if (stagedApproveCount.value > 0) {
    return `撤销通过 ${moderation.adminStagedApproved[stagedApproveCount.value - 1]}`;
  }
  if (stagedRejectCount.value > 0) {
    return `撤销剔除 ${moderation.adminStagedRejected[stagedRejectCount.value - 1]}`;
  }
  return "暂无可撤销项";
});
const mergedPayload = computed(() => moderation.buildExportPayload());
const mergedRejectedCount = computed(() => mergedPayload.value.rejected_bvids.length);
const mergedApprovedCount = computed(() => mergedPayload.value.approved_bvids.length);
const caps = computed(() => moderation.capabilities);
const editOverridesUrl = computed(() => moderation.editOverridesUrl);
const statPrefix = computed(() => (caps.value.realtime ? "已同步" : "暂存"));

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
  const suffix = overridesMissing.value ? "，仅包含本地暂存" : "";
  ui.showToast(
    `已导出 ktv_overrides.json（通过 ${payload.approved_bvids.length} / 剔除 ${payload.rejected_bvids.length}）${suffix}`
  );
}

async function copyRejectedBvids(): Promise<void> {
  const payload = moderation.buildExportPayload();
  const text = JSON.stringify(payload.rejected_bvids, null, 2);
  if (await ui.copyText(text)) {
    const suffix = overridesMissing.value ? "，仅包含本地暂存" : "";
    ui.showToast(`已复制 ${payload.rejected_bvids.length} 个视频编号${suffix}`);
  } else {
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
          {{ statPrefix }}：通过 <strong>{{ stagedApproveCount }}</strong> / 剔除 <strong>{{ stagedRejectCount }}</strong><template v-if="mergedApprovedCount > stagedApproveCount || mergedRejectedCount > stagedRejectCount">（全库 {{ mergedApprovedCount }}/{{ mergedRejectedCount }}）</template>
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
          未读到原审核记录。导出只含本地暂存，请勿直接覆盖原文件。
        </template>
        <template v-else>
          未读到原审核记录，只显示本次剔除的字幕。
        </template>
      </div>

      <div class="ktv-admin-dock-actions">
        <button
          type="button"
          class="ktv-admin-btn"
          data-ktv-admin-undo="1"
          :disabled="totalStagedCount === 0"
          :title="lastActionTitle"
          @click="ktv.undoLastAdminAction()"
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
          复制剔除编号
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
