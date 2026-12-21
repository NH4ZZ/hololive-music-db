<script setup lang="ts">
import { computed } from "vue";
import { selectVisibleUploaderPills } from "@/domain/ktv/filter";
import { useKtvStore } from "@/stores/ktv";

const ktv = useKtvStore();

const displayedUploaders = computed(() =>
  selectVisibleUploaderPills(ktv.uploaderGroups, String(ktv.uploader || "ALL"), 18)
);
</script>

<template>
  <div v-if="ktv.mode === 'uploader' && ktv.uploaderGroups.length > 0" id="ktvSubBar" class="ktv-sub-bar">
    <div class="ktv-sub-bar-inner">
      <div class="ktv-sub-pills ktv-up-scroll" role="group" aria-label="按来源 UP 主筛选">
        <button
          type="button"
          class="ktv-sub-pill"
          :class="{ active: ktv.uploader === 'ALL' }"
          data-ktv-uploader="ALL"
          @click="ktv.selectUploader('ALL')"
        >
          全部 UP 主 ({{ ktv.uploaderGroups.length }})
        </button>
        <button
          v-for="g in displayedUploaders"
          :key="g.uid"
          type="button"
          class="ktv-sub-pill"
          :class="{ active: String(ktv.uploader) === g.uid }"
          :data-ktv-uploader="g.uid"
          @click="ktv.selectUploader(g.uid)"
        >
          <span>{{ g.name }}</span>
          <span v-if="g.isOwner" class="ktv-owner-tag">站长</span>
          <em>{{ g.videos.length }}</em>
        </button>
      </div>
    </div>
  </div>
</template>
