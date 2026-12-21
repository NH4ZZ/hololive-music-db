<script setup lang="ts">
import { onBeforeUnmount, watch } from "vue";
import { useKtvStore } from "@/stores/ktv";
import KtvVersionActions from "./KtvVersionActions.vue";
import KtvVersionLabels from "./KtvVersionLabels.vue";
import KtvVersionPreview from "./KtvVersionPreview.vue";
import KtvVersionSource from "./KtvVersionSource.vue";
import KtvVersionWatchLink from "./KtvVersionWatchLink.vue";
import { useKtvVersions } from "./useKtvVersions";

const ktv = useKtvStore();
const { bundle, accentStyle, performerLine, items, languageOptions, visible, preview, matchNotice } =
  useKtvVersions();

function setBodyOpen(open: boolean): void {
  if (typeof document !== "undefined") document.body.classList.toggle("ktv-modal-open", open);
}

watch(() => Boolean(preview.value), setBodyOpen, { immediate: true, flush: "sync" });
onBeforeUnmount(() => setBodyOpen(false));
</script>

<template>
  <Teleport to="body">
    <div
      v-if="bundle && preview"
      id="ktvVersionModal"
      class="ktv-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ktvModalTitle"
    >
      <div class="ktv-modal-backdrop" data-ktv-modal-close="1" @click="ktv.closeVersionModal()" />

      <div v-if="items.length === 1" class="ktv-modal-card is-single" role="document" :style="accentStyle">
        <button
          type="button"
          class="ktv-modal-float-close"
          data-ktv-modal-close="1"
          title="关闭 (Esc)"
          aria-label="关闭弹窗"
          @click="ktv.closeVersionModal()"
        >
          ×
        </button>

        <KtvVersionPreview :item="preview" />
        <div class="ktv-single-body">
          <div
            v-if="matchNotice"
            class="ktv-modal-notice"
            :class="{ 'is-pending': preview.isPendingReview }"
            role="status"
          >
            {{ matchNotice }}
          </div>
          <div class="ktv-single-content">
            <div class="ktv-single-head">
              <h3 id="ktvModalTitle" class="ktv-single-title">{{ bundle.headingTitle }}</h3>
              <div v-if="performerLine" class="ktv-single-performer">{{ performerLine }}</div>
              <div
                v-if="preview.video.title.trim() !== bundle.headingTitle.trim()"
                class="ktv-single-raw-title"
                :title="preview.video.title"
              >
                {{ preview.video.title }}
              </div>
            </div>
            <KtvVersionLabels :item="preview" />
            <div class="ktv-single-foot">
              <div class="ktv-single-meta-stack">
                <KtvVersionSource :item="preview" placement="single" />
              </div>
              <KtvVersionWatchLink :item="preview" class="is-lg" />
            </div>
            <div class="ktv-report-row">
              <KtvVersionActions :item="preview" placement="single" />
            </div>
          </div>
        </div>
      </div>

      <div v-else class="ktv-modal-card is-multi" role="document" :style="accentStyle">
        <div class="ktv-modal-head">
          <div class="ktv-modal-titles">
            <h3 id="ktvModalTitle" class="ktv-modal-title">{{ bundle.headingTitle }}</h3>
            <div class="ktv-modal-sub">
              <span v-if="performerLine">{{ performerLine }}</span>
              <span>{{ items.length }} 个字幕版本，按播放量排序</span>
            </div>
          </div>
          <button
            type="button"
            class="ktv-modal-close"
            data-ktv-modal-close="1"
            title="关闭 (Esc)"
            aria-label="关闭弹窗"
            @click="ktv.closeVersionModal()"
          >
            ×
          </button>
        </div>
        <div
          v-if="matchNotice"
          class="ktv-modal-notice"
          :class="{ 'is-pending': preview.isPendingReview }"
          role="status"
        >
          {{ matchNotice }}
        </div>
        <div class="ktv-modal-split">
          <div class="ktv-modal-preview">
            <KtvVersionPreview :item="preview" :items="items" />
          </div>
          <div class="ktv-modal-right">
            <div
              v-if="languageOptions.length"
              class="ktv-modal-lang-bar"
              role="group"
              aria-label="按填词与双语版本筛选"
            >
              <button
                v-for="option in languageOptions"
                :key="option.key"
                type="button"
                class="ktv-lang-pill"
                :class="{ active: ktv.versionModalLangFilter === option.key }"
                :aria-pressed="ktv.versionModalLangFilter === option.key"
                :data-ktv-lang-filter="option.key"
                @click="ktv.setVersionModalLangFilter(option.key)"
              >
                {{ option.label }} {{ option.count }}
              </button>
            </div>
            <div class="ktv-modal-list">
              <div
                v-for="item in visible"
                :key="item.video.bvid"
                class="ktv-modal-item"
                :class="{ 'is-preview-active': item.video.bvid === preview.video.bvid }"
                :data-ktv-preview-bvid="item.video.bvid"
                @mouseenter="ktv.setVersionModalPreviewBvid(item.video.bvid)"
                @click="ktv.setVersionModalPreviewBvid(item.video.bvid)"
              >
                <div class="ktv-modal-item-main">
                  <KtvVersionLabels :item="item" />
                  <KtvVersionSource :item="item" placement="row" />
                </div>
                <div class="ktv-modal-item-side">
                  <KtvVersionWatchLink :item="item" />
                  <KtvVersionActions :item="item" placement="row" />
                </div>
              </div>
            </div>
            <div class="ktv-report-row is-multi-foot">
              <KtvVersionActions :item="preview" placement="footer" />
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.ktv-modal-sub {
  column-gap: 12px;
}

.ktv-modal-notice.is-pending {
  background: rgba(217, 119, 6, 0.12);
  border-color: rgba(217, 119, 6, 0.35);
  color: #92400e;
}

[data-theme="dark"] .ktv-modal-notice.is-pending {
  background: rgba(245, 158, 11, 0.16);
  border-color: rgba(245, 158, 11, 0.38);
  color: #fde68a;
}
</style>
