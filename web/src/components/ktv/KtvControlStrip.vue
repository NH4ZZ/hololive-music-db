<script setup lang="ts">
import { computed } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { parseKtvPerformer } from "@/domain/ktv/helpers";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useUiStore } from "@/stores/ui";
import UnitCollage from "./UnitCollage.vue";

const catalog = useCatalogStore();
const ktv = useKtvStore();
const ui = useUiStore();

const parsedPerformer = computed(() => parseKtvPerformer(ui.ktvPerformer));

const selectedMeta = computed(() => {
  const p = parsedPerformer.value;
  if (p.scope === "all") return null;
  if (p.scope === "member") {
    const m = catalog.membersById.get(p.key);
    return {
      scope: "member" as const,
      key: p.key,
      label: m ? m.zhName || m.name || p.key : p.key,
      count: ktv.performerCounts.singerCountMap.get(p.key) || 0,
      avatarUrl: catalog.getMemberAvatarUrl(p.key),
      color: catalog.getMemberColor(p.key),
    };
  }
  return {
    scope: "unit" as const,
    key: p.key,
    label: p.key,
    count: ktv.performerCounts.unitCountMap.get(p.key) || 0,
    avatarUrl: "",
    color: "",
  };
});
</script>

<template>
  <div id="ktvControlStrip" class="ktv-control-strip">
    <div id="ktvArtistPickerSlot" class="ktv-artist-slot">
      <button
        v-if="!selectedMeta"
        type="button"
        class="ktv-picker-trigger"
        data-ktv-picker-open="1"
        aria-haspopup="dialog"
        aria-label="点歌台，选择成员或组合"
        @click="ktv.openPicker(false)"
      >
        <svg class="ktv-picker-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
          <rect x="6.5" y="2.2" width="5" height="8.2" rx="2.5" stroke="currentColor" stroke-width="1.6" />
          <path d="M4 8.6a5 5 0 0 0 10 0M9 13.6v2.2M6.4 15.8h5.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
        <span class="ktv-picker-trigger-label">点歌台</span>
        <svg class="ktv-picker-arrow" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
          <path d="M6 4l4 4-4 4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>

      <div v-else class="ktv-picker-selected-group">
        <button
          type="button"
          class="ktv-picker-trigger is-selected"
          data-ktv-picker-open="1"
          aria-haspopup="dialog"
          title="更换演唱者或组合"
          @click="ktv.openPicker(false)"
        >
          <AvatarBadge
            v-if="selectedMeta.scope === 'member'"
            :url="selectedMeta.avatarUrl"
            :label="selectedMeta.label"
            :color="selectedMeta.color"
            size-class="av-picker-btn"
          />
          <UnitCollage
            v-else
            :unit-name="selectedMeta.key"
            size-class="is-xs"
          />
          <span class="ktv-picker-trigger-label">{{ selectedMeta.label }}</span>
          <span class="ktv-picker-trigger-meta">{{ selectedMeta.count }} 首 KTV</span>
          <span class="ktv-picker-switch-hint">更换</span>
        </button>
        <button
          type="button"
          class="ktv-picker-clear"
          data-ktv-clear-performer="1"
          title="清除演唱者筛选"
          aria-label="清除演唱者筛选"
          @click="ktv.clearPerformer()"
        >
          ×
        </button>
      </div>
    </div>

    <div id="ktvModeSwitch" class="ktv-mode-switch" role="tablist" aria-label="KTV 浏览视图切换">
      <button
        type="button"
        class="ktv-mode-btn"
        :class="{ active: ktv.mode === 'all' }"
        data-ktv-mode="all"
        role="tab"
        :aria-selected="ktv.mode === 'all'"
        @click="ktv.setMode('all')"
      >
        全部曲目
      </button>
      <button
        type="button"
        class="ktv-mode-btn"
        :class="{ active: ktv.mode === 'uploader' }"
        data-ktv-mode="uploader"
        role="tab"
        :aria-selected="ktv.mode === 'uploader'"
        @click="ktv.setMode('uploader')"
      >
        按 UP 主
      </button>
    </div>
  </div>
</template>

<style scoped>
@media (max-width: 520px) {
  .ktv-control-strip { gap: 8px; }
  .ktv-artist-slot { min-width: 0; }
  .ktv-picker-trigger, .ktv-mode-btn { padding-inline: 9px; }
  .ktv-mode-btn { font-size: 0.8rem; }
  .ktv-picker-trigger.is-selected .ktv-picker-switch-hint { display: none; }
}
</style>
