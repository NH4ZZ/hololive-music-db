<script setup lang="ts">
import { computed } from "vue";
import { filterKtvVideos } from "@/domain/ktv/filter";
import { useCatalogStore } from "@/stores/catalog";
import { useModerationStore } from "@/stores/moderation";
import { useUiStore } from "@/stores/ui";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ui = useUiStore();

const matchedVideos = computed(() =>
  filterKtvVideos(
    moderation.visibleKtvVideos,
    { performer: ui.ktvPerformer, search: "" },
    catalog.membersById
  )
);
</script>

<template>
  <section id="ktvView" class="stage-view ktv-panel">
    <!-- 遵循冻结约束：主列表右侧切换栏仅保留「全部曲目 / 按来源 UP 主」，不恢复「热门缺口」 -->
    <div id="ktvControlStrip" class="ktv-control-strip">
      <div id="ktvArtistPickerSlot" class="ktv-artist-slot">
        <button type="button" class="ktv-picker-trigger" disabled>
          <span>点歌台 · 选择演唱者 / 团体（P4 接入，含热门缺口入口）</span>
        </button>
      </div>
      <div id="ktvModeSwitch" class="ktv-mode-switch" role="tablist" aria-label="KTV 浏览视图切换">
        <button type="button" class="ktv-mode-btn active" data-ktv-mode="all" role="tab" aria-selected="true">
          全部曲目
        </button>
        <button type="button" class="ktv-mode-btn" data-ktv-mode="uploader" role="tab" aria-selected="false" disabled>
          按来源 UP 主
        </button>
      </div>
    </div>

    <div class="empty-state">
      <p>
        <strong>KTV 字幕专区将于 P4 阶段完成组件化</strong>
      </p>
      <p>
        当前已通过统一数据层加载
        <strong id="ktvSummary">{{ matchedVideos.length.toLocaleString() }} 个</strong>
        可见 KTV 条目（全量原始 {{ catalog.ktv.videos.length }} 条，当前筛选演唱者：<code>{{ ui.ktvPerformer }}</code>）。
      </p>
    </div>
  </section>
</template>
