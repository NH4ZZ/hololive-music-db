<script setup lang="ts">
import { computed } from "vue";
import { useKtvStore } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import type { KtvVersionItem } from "./useKtvVersions";

const props = defineProps<{ item: KtvVersionItem; placement: "single" | "row" | "footer" }>();
const ktv = useKtvStore();
const moderation = useModerationStore();
const bvid = computed(() => props.item.video.bvid);
const compact = computed(() => props.placement === "row");
const rejectLabel = computed(() => moderation.capabilities.realtime ? "全站剔除" : "暂存剔除");
</script>

<template>
  <div :class="compact ? 'ktv-modal-item-mini-acts' : 'ktv-modal-foot-actions'">
    <button
      :id="placement === 'footer' ? 'ktvModalHideBtn' : undefined"
      type="button"
      class="ktv-foot-act-btn"
      :class="{ 'is-xs': compact }"
      :data-ktv-user-hide="bvid"
      :title="`仅在当前浏览器隐藏 ${bvid}`"
      @click.stop="ktv.hideForUser(bvid)"
    >
      本地隐藏
    </button>
    <button
      v-if="moderation.adminMode"
      :id="placement === 'footer' ? 'ktvModalRejectBtn' : undefined"
      type="button"
      class="ktv-foot-act-btn is-danger"
      :class="{ 'is-xs': compact }"
      :data-ktv-admin-reject="bvid"
      :title="`${rejectLabel} ${bvid}`"
      @click.stop="ktv.stageAdminReject(bvid)"
    >
      {{ rejectLabel }}
    </button>
  </div>
  <a
    v-if="!compact"
    :id="placement === 'footer' ? 'ktvModalReportLink' : undefined"
    class="ktv-report-link"
    :href="item.reportUrl"
    target="_blank"
    rel="noopener noreferrer"
    :title="`反馈 ${bvid} 非 KTV 或信息有误`"
  >
    报错
  </a>
</template>
