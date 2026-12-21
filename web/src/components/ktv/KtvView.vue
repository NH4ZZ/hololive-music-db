<script setup lang="ts">
import { useKtvStore } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import KtvCard from "./KtvCard.vue";
import KtvControlStrip from "./KtvControlStrip.vue";
import KtvCoverageStrip from "./KtvCoverageStrip.vue";
import KtvHiddenBanner from "./KtvHiddenBanner.vue";
import KtvSubBar from "./KtvSubBar.vue";
import KtvToolbar from "./KtvToolbar.vue";
import KtvUploaderGroups from "./KtvUploaderGroups.vue";

const moderation = useModerationStore();
const ktv = useKtvStore();
</script>

<template>
  <section id="ktvView" class="stage-view ktv-panel">
    <KtvToolbar />
    <KtvControlStrip />
    <KtvHiddenBanner />
    <KtvCoverageStrip />
    <KtvSubBar />

    <!-- 未导入数据空态 -->
    <div v-if="moderation.visibleKtvVideos.length === 0" id="ktvVideoGrid" class="ktv-grid">
      <div class="empty-state" style="grid-column: 1 / -1">
        <p><strong>还没有导入 B 站 KTV 字幕视频数据</strong></p>
        <p>
          请在项目根目录运行 <code>python fetch_bili_ktv.py</code>，脚本会自动抓取指定 UP 主的 Hololive KTV 字幕视频并写入
          <code>assets/ktv_videos.js</code>，完成后刷新本页即可展示！
        </p>
      </div>
    </div>

    <!-- 按来源 UP 主模式 -->
    <template v-else-if="ktv.mode === 'uploader'">
      <div v-if="ktv.uploaderGroups.length === 0" id="ktvVideoGrid" class="ktv-grid">
        <div class="empty-state" style="grid-column: 1 / -1">
          当前筛选条件下暂无匹配的 KTV 字幕视频。
        </div>
      </div>

      <div v-else-if="ktv.activeUploaderGroup" id="ktvVideoGrid" class="ktv-grid">
        <KtvCard
          v-for="v in ktv.activeUploaderGroup.videos"
          :key="v.bvid"
          :video="v"
        />
      </div>

      <KtvUploaderGroups v-else :groups="ktv.uploaderGroups" />
    </template>

    <!-- 全部曲目模式 -->
    <div v-else id="ktvVideoGrid" class="ktv-grid">
      <div
        v-if="ktv.filteredSortedVideos.length === 0"
        class="empty-state"
        style="grid-column: 1 / -1"
      >
        当前筛选条件下暂无匹配的 KTV 字幕视频。
      </div>
      <KtvCard
        v-for="v in ktv.filteredSortedVideos"
        :key="v.bvid"
        :video="v"
      />
    </div>
  </section>
</template>
