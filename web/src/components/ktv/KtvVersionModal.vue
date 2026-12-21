<script setup lang="ts">
import { computed, onBeforeUnmount, watch } from "vue";
import { formatCompactViews, formatDuration, normalizeKtvDate } from "@/domain/format";
import {
  getBiliSpaceUrl,
  getKtvVideoUrl,
  normalizeKtvCoverUrl,
} from "@/domain/ktv/helpers";
import {
  getKtvLangVersionTag,
  parseKtvVersionLabel,
  parseKtvVocalTags,
  type KtvLangVersionTag,
  type KtvVocalTag,
} from "@/domain/ktv/versionGroup";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore, type KtvModalLangFilter } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import type { KtvVideo } from "@/types";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ktv = useKtvStore();

const bundle = computed(() => ktv.activeVersionModalBundle);

function clearBodyModalOpen(): void {
  if (typeof document !== "undefined") {
    document.body.classList.remove("ktv-modal-open");
  }
}

onBeforeUnmount(clearBodyModalOpen);

interface EnrichedItem {
  video: KtvVideo;
  url: string;
  spaceUrl: string;
  cover: string;
  dur: string;
  pubDate: string;
  upName: string;
  isOwner: boolean;
  isTrustedUploader: boolean;
  isPendingReview: boolean;
  langTag: KtvLangVersionTag | null;
  versionLabel: string;
  vocalTags: KtvVocalTag[];
  reportUrl: string;
}

const accentStyle = computed(() => {
  const leadMemberId = bundle.value?.clicked.singerIds?.[0] || "";
  const color = leadMemberId ? catalog.getMemberColor(leadMemberId) : "";
  return color ? { "--ktv-modal-accent": color } : undefined;
});

const performerLine = computed(() => {
  if (!bundle.value) return "";
  const clicked = bundle.value.clicked;
  const singerNames = (clicked.singerIds || [])
    .map((id) => catalog.membersById.get(id))
    .filter((m): m is NonNullable<typeof m> => Boolean(m))
    .map((m) => m.zhName || m.name);
  const groupNames = clicked.groupIds || [];
  return [...groupNames, ...singerNames].slice(0, 5).join(" / ");
});

const enrichedItems = computed<EnrichedItem[]>(() => {
  const b = bundle.value;
  if (!b) return [];
  return b.items.map((v) => {
    const vis = moderation.getVideoVisibility(v);
    return {
      video: v,
      url: getKtvVideoUrl(v),
      spaceUrl: getBiliSpaceUrl(v.uid),
      cover: normalizeKtvCoverUrl(v.cover),
      dur: typeof v.duration === "number" ? formatDuration(v.duration) : v.duration || "",
      pubDate: normalizeKtvDate(v.publishDate),
      upName: v.uploader || `UID ${v.uid}`,
      isOwner: vis.isOwner,
      isTrustedUploader: vis.isTrustedUploader,
      isPendingReview: vis.isPendingReview,
      langTag: getKtvLangVersionTag(v),
      versionLabel: parseKtvVersionLabel(v, b.matchedSongs),
      vocalTags: parseKtvVocalTags(v),
      reportUrl: moderation.buildReportUrl(v),
    };
  });
});

const singleItem = computed(() => (enrichedItems.value.length === 1 ? enrichedItems.value[0] : null));

const langCounts = computed(() => {
  const list = enrichedItems.value;
  const distinctKeys = new Set(list.map((x) => (x.langTag ? x.langTag.key : "plain")));
  const plain = list.filter((x) => !x.langTag).length;
  const enAdapt = list.filter((x) => x.langTag?.key === "en_adapt").length;
  const jaAdapt = list.filter((x) => x.langTag?.key === "ja_adapt").length;
  const bilingual = list.filter((x) => x.langTag?.key === "bilingual").length;
  const showPills = distinctKeys.size >= 2 && enAdapt + jaAdapt + bilingual > 0;
  return { total: list.length, plain, enAdapt, jaAdapt, bilingual, showPills };
});

const filteredMultiItems = computed<EnrichedItem[]>(() => {
  const filter = ktv.versionModalLangFilter;
  return enrichedItems.value.filter((x) => {
    if (filter === "plain") return !x.langTag;
    if (filter === "en_adapt") return x.langTag?.key === "en_adapt";
    if (filter === "ja_adapt") return x.langTag?.key === "ja_adapt";
    if (filter === "bilingual") return x.langTag?.key === "bilingual";
    return true;
  });
});

const previewEntry = computed<EnrichedItem | null>(() => {
  const list = filteredMultiItems.value;
  const found = list.find((x) => x.video.bvid === ktv.versionModalPreviewBvid);
  return found ?? list[0] ?? enrichedItems.value[0] ?? null;
});

const isModalRendered = computed(() =>
  Boolean(bundle.value && (singleItem.value || previewEntry.value))
);

watch(
  isModalRendered,
  (open) => {
    if (typeof document !== "undefined") {
      document.body.classList.toggle("ktv-modal-open", open);
    }
  },
  { immediate: true, flush: "sync" }
);

// 弹窗内隐藏/剔除清空当前语种分组时，若同组仍有其他条目则自动切回「全部」
watch(
  () => [filteredMultiItems.value.length, enrichedItems.value.length, ktv.versionModalLangFilter] as const,
  ([filteredLen, totalLen, langFilter]) => {
    if (totalLen > 0 && filteredLen === 0 && langFilter !== "ALL") {
      ktv.setVersionModalLangFilter("ALL");
    }
  }
);

interface DistinctCoverEntry {
  bvid: string;
  cover: string;
  uploader: string;
}

const distinctCovers = computed<DistinctCoverEntry[]>(() => {
  const out: DistinctCoverEntry[] = [];
  const seen = new Set<string>();
  for (const entry of enrichedItems.value) {
    if (entry.cover && !seen.has(entry.cover)) {
      seen.add(entry.cover);
      out.push({ bvid: entry.video.bvid, cover: entry.cover, uploader: entry.video.uploader || "" });
    }
  }
  return out.length >= 2 && out.length <= 3 ? out : [];
});

function setLangFilter(next: KtvModalLangFilter): void {
  ktv.setVersionModalLangFilter(next);
}

function setPreview(bvid: string): void {
  if (bvid && bvid !== ktv.versionModalPreviewBvid) {
    ktv.setVersionModalPreviewBvid(bvid);
  }
}

function getRejectButtonTitle(bvid: string): string {
  return moderation.capabilities.realtime
    ? `立即全站剔除 ${bvid}`
    : `暂存全站剔除 ${bvid} 到 rejected_bvids`;
}

function isThumbActive(c: DistinctCoverEntry): boolean {
  const active = previewEntry.value;
  if (!active) return false;
  return Boolean((c.cover && c.cover === active.cover) || c.bvid === active.video.bvid);
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="bundle"
      id="ktvVersionModal"
      class="ktv-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ktvModalTitle"
    >
      <div class="ktv-modal-backdrop" data-ktv-modal-close="1" @click="ktv.closeVersionModal()" />

      <!-- 情况 A：单曲单来源（1 条）— 垂直大封面海报布局 -->
      <div
        v-if="singleItem"
        class="ktv-modal-card is-single"
        role="document"
        :style="accentStyle"
      >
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

        <a
          class="ktv-single-poster"
          :href="singleItem.url"
          target="_blank"
          rel="noopener noreferrer"
          :aria-label="`前往 B 站观看 ${singleItem.video.title}`"
        >
          <img
            v-if="singleItem.cover"
            :src="singleItem.cover"
            :alt="singleItem.video.title"
            referrerpolicy="no-referrer"
          />
          <span v-if="singleItem.dur" class="ktv-poster-dur">{{ singleItem.dur }}</span>
          <span class="ktv-poster-jump">
            <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
              <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
            </svg>
            <span>前往 B 站观看</span>
          </span>
        </a>

        <div class="ktv-single-body">
          <div v-if="bundle.isOutOfCatalog" class="ktv-modal-notice" role="status">
            库外 / 主曲库暂未收录该正式翻唱或原曲，仍可直接前往 B 站观看
          </div>
          <div v-if="singleItem.isPendingReview" class="ktv-modal-notice is-pending" role="status">
            外部 UP 主自动收录条目，尚未人工核验；如非 KTV 字幕可点击下方隐藏或报错
          </div>

          <div class="ktv-single-content">
            <div class="ktv-single-head">
              <h3 id="ktvModalTitle" class="ktv-single-title">{{ bundle.headingTitle }}</h3>
              <div v-if="performerLine" class="ktv-single-performer">{{ performerLine }}</div>
              <div
                v-if="singleItem.video.title && singleItem.video.title.trim() !== bundle.headingTitle.trim()"
                class="ktv-single-raw-title"
                :title="singleItem.video.title"
              >
                {{ singleItem.video.title }}
              </div>
            </div>

            <div class="ktv-modal-field-row">
              <span v-if="singleItem.langTag" class="ktv-lang-tag" :class="singleItem.langTag.cls">
                【{{ singleItem.langTag.label }}】
              </span>
              <span class="ktv-modal-ver">version：<strong>{{ singleItem.versionLabel }}</strong></span>
              <div class="ktv-modal-vocals">
                <span
                  v-for="(t, i) in singleItem.vocalTags"
                  :key="`${t.cls}-${i}`"
                  class="ktv-vocal-tag"
                  :class="t.cls"
                >
                  {{ t.label }}
                </span>
              </div>
            </div>

            <div class="ktv-single-foot">
              <div class="ktv-single-meta-stack">
                <div class="ktv-modal-author-row">
                  <span class="ktv-modal-author-label">来源：</span>
                  <a
                    class="ktv-modal-up-link"
                    :href="singleItem.spaceUrl"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {{ singleItem.upName }}
                  </a>
                  <span v-if="singleItem.isOwner" class="ktv-owner-tag">站长</span>
                  <span v-else-if="singleItem.isTrustedUploader" class="ktv-trusted-tag">信任</span>
                  <span
                    v-if="singleItem.isPendingReview"
                    class="ktv-pending-tag"
                    data-ktv-pending-badge="1"
                  >
                    待核验
                  </span>
                </div>
                <div class="ktv-modal-stats">
                  <span>
                    <svg class="ui-ico" viewBox="0 0 16 16" width="13" height="13" fill="currentColor" aria-hidden="true">
                      <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
                    </svg>
                    {{ formatCompactViews(singleItem.video.views || 0) }} 播放
                  </span>
                  <span v-if="singleItem.pubDate">
                    <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
                      <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
                      <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                    </svg>
                    {{ singleItem.pubDate }}
                  </span>
                  <span v-if="singleItem.dur">时长 {{ singleItem.dur }}</span>
                </div>
              </div>

              <a
                class="ktv-modal-go-btn is-lg"
                :href="singleItem.url"
                target="_blank"
                rel="noopener noreferrer"
                :aria-label="`前往 B 站观看 ${singleItem.video.title}`"
              >
                <span>去 B 站</span>
                <svg class="ui-ico" viewBox="0 0 14 14" width="12" height="12" fill="none" aria-hidden="true">
                  <path d="M5.5 3H11v5.5M11 3L4 10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </a>
            </div>

            <div class="ktv-report-row">
              <div class="ktv-modal-foot-actions">
                <button
                  type="button"
                  class="ktv-foot-act-btn"
                  :data-ktv-user-hide="singleItem.video.bvid"
                  :title="`仅在当前浏览器隐藏 ${singleItem.video.bvid}`"
                  @click="ktv.hideForUser(singleItem.video.bvid)"
                >
                  对我隐藏
                </button>
                <button
                  v-if="moderation.adminMode"
                  type="button"
                  class="ktv-foot-act-btn is-danger"
                  :data-ktv-admin-reject="singleItem.video.bvid"
                  :title="getRejectButtonTitle(singleItem.video.bvid)"
                  @click="ktv.stageAdminReject(singleItem.video.bvid)"
                >
                  全站剔除
                </button>
              </div>
              <a
                class="ktv-report-link"
                :href="singleItem.reportUrl"
                target="_blank"
                rel="noopener noreferrer"
                :title="`反馈 ${singleItem.video.bvid} 非 KTV 或信息有误`"
              >
                报错 / 非 KTV
              </a>
            </div>
          </div>
        </div>
      </div>

      <!-- 情况 B：多来源 / 多版本（>= 2 条）— 左右分栏布局 -->
      <div
        v-else-if="previewEntry"
        class="ktv-modal-card is-multi"
        role="document"
        :style="accentStyle"
      >
        <div class="ktv-modal-head">
          <div class="ktv-modal-titles">
            <h3 id="ktvModalTitle" class="ktv-modal-title">{{ bundle.headingTitle }}</h3>
            <div class="ktv-modal-sub">
              <template v-if="performerLine">
                <span>{{ performerLine }}</span>
                <span>·</span>
              </template>
              <span>共 {{ bundle.items.length }} 个 B 站字幕版本（按播放量排序）</span>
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

        <div v-if="bundle.isOutOfCatalog" class="ktv-modal-notice" role="status">
          库外 / 主曲库暂未收录该正式翻唱或原曲，仍可直接前往 B 站观看
        </div>

        <div class="ktv-modal-split">
          <div class="ktv-modal-preview">
            <a
              id="ktvPreviewLink"
              class="ktv-preview-stage"
              :href="previewEntry.url"
              target="_blank"
              rel="noopener noreferrer"
              :aria-label="`前往 B 站观看 ${previewEntry.video.title}`"
            >
              <img
                id="ktvPreviewImg"
                :src="previewEntry.cover"
                :alt="previewEntry.video.title"
                referrerpolicy="no-referrer"
              />
              <span id="ktvPreviewDur" class="ktv-poster-dur" :class="{ hidden: !previewEntry.dur }">
                {{ previewEntry.dur }}
              </span>
              <span class="ktv-poster-jump">
                <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
                  <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
                </svg>
                <span>去 B 站</span>
              </span>
            </a>

            <div
              v-if="distinctCovers.length > 0"
              class="ktv-preview-thumbs"
              role="group"
              aria-label="切换预览封面"
            >
              <button
                v-for="(c, idx) in distinctCovers"
                :key="c.bvid"
                type="button"
                class="ktv-preview-thumb-btn"
                :class="{ active: isThumbActive(c) }"
                :data-ktv-preview-bvid="c.bvid"
                :data-ktv-preview-cover="c.cover"
                :title="`预览封面 ${idx + 1}${c.uploader ? `（${c.uploader}）` : ''}`"
                @mouseenter="setPreview(c.bvid)"
                @click="setPreview(c.bvid)"
              >
                <img :src="c.cover" alt="" referrerpolicy="no-referrer" />
              </button>
            </div>

            <div id="ktvPreviewCaption" class="ktv-preview-caption">
              <div class="ktv-preview-badges">
                <span
                  v-if="previewEntry.langTag"
                  class="ktv-lang-tag"
                  :class="previewEntry.langTag.cls"
                >
                  【{{ previewEntry.langTag.label }}】
                </span>
                <span class="ktv-preview-ver">{{ previewEntry.versionLabel }}</span>
              </div>
              <div class="ktv-preview-title" :title="previewEntry.video.title">
                {{ previewEntry.video.title }}
              </div>
              <div class="ktv-preview-meta">
                <span>
                  来源：{{ previewEntry.upName }}
                  <span v-if="previewEntry.isOwner" class="ktv-owner-tag">站长</span>
                  <span v-else-if="previewEntry.isTrustedUploader" class="ktv-trusted-tag">信任</span>
                  <span
                    v-if="previewEntry.isPendingReview"
                    class="ktv-pending-tag"
                    data-ktv-pending-badge="1"
                  >
                    待核验
                  </span>
                </span>
                <span>
                  <svg class="ui-ico" viewBox="0 0 16 16" width="13" height="13" fill="currentColor" aria-hidden="true">
                    <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
                  </svg>
                  {{ formatCompactViews(previewEntry.video.views || 0) }}{{ previewEntry.pubDate ? ` · ${previewEntry.pubDate}` : "" }}
                </span>
              </div>
            </div>
          </div>

          <div class="ktv-modal-right">
            <div
              v-if="langCounts.showPills"
              class="ktv-modal-lang-bar"
              role="group"
              aria-label="按填词与双语版本筛选"
            >
              <button
                type="button"
                class="ktv-lang-pill"
                :class="{ active: ktv.versionModalLangFilter === 'ALL' }"
                data-ktv-lang-filter="ALL"
                @click="setLangFilter('ALL')"
              >
                全部 {{ langCounts.total }}
              </button>
              <button
                v-if="langCounts.plain > 0"
                type="button"
                class="ktv-lang-pill"
                :class="{ active: ktv.versionModalLangFilter === 'plain' }"
                data-ktv-lang-filter="plain"
                @click="setLangFilter('plain')"
              >
                常规 {{ langCounts.plain }}
              </button>
              <button
                v-if="langCounts.enAdapt > 0"
                type="button"
                class="ktv-lang-pill"
                :class="{ active: ktv.versionModalLangFilter === 'en_adapt' }"
                data-ktv-lang-filter="en_adapt"
                @click="setLangFilter('en_adapt')"
              >
                英语填词 {{ langCounts.enAdapt }}
              </button>
              <button
                v-if="langCounts.jaAdapt > 0"
                type="button"
                class="ktv-lang-pill"
                :class="{ active: ktv.versionModalLangFilter === 'ja_adapt' }"
                data-ktv-lang-filter="ja_adapt"
                @click="setLangFilter('ja_adapt')"
              >
                日语填词 {{ langCounts.jaAdapt }}
              </button>
              <button
                v-if="langCounts.bilingual > 0"
                type="button"
                class="ktv-lang-pill"
                :class="{ active: ktv.versionModalLangFilter === 'bilingual' }"
                data-ktv-lang-filter="bilingual"
                @click="setLangFilter('bilingual')"
              >
                双语/混合 {{ langCounts.bilingual }}
              </button>
            </div>

            <div class="ktv-modal-list">
              <div
                v-if="filteredMultiItems.length === 0"
                class="empty-state"
                style="padding: 28px 16px"
              >
                当前版本筛选下暂无条目
              </div>

              <div
                v-for="item in filteredMultiItems"
                :key="item.video.bvid"
                class="ktv-modal-item"
                :class="{ 'is-preview-active': item.video.bvid === previewEntry.video.bvid }"
                :data-ktv-preview-bvid="item.video.bvid"
                @mouseenter="setPreview(item.video.bvid)"
                @click="setPreview(item.video.bvid)"
              >
                <div class="ktv-modal-item-main">
                  <div class="ktv-modal-field-row">
                    <span v-if="item.langTag" class="ktv-lang-tag" :class="item.langTag.cls">
                      【{{ item.langTag.label }}】
                    </span>
                    <span class="ktv-modal-ver">version：<strong>{{ item.versionLabel }}</strong></span>
                    <div class="ktv-modal-vocals">
                      <span
                        v-for="(t, i) in item.vocalTags"
                        :key="`${t.cls}-${i}`"
                        class="ktv-vocal-tag"
                        :class="t.cls"
                      >
                        {{ t.label }}
                      </span>
                    </div>
                  </div>
                  <div class="ktv-modal-author-row">
                    <span class="ktv-modal-author-label">来源：</span>
                    <a
                      class="ktv-modal-up-link"
                      :href="item.spaceUrl"
                      target="_blank"
                      rel="noopener noreferrer"
                      @click.stop
                    >
                      {{ item.upName }}
                    </a>
                    <span v-if="item.isOwner" class="ktv-owner-tag">站长</span>
                    <span v-else-if="item.isTrustedUploader" class="ktv-trusted-tag">信任</span>
                    <span
                      v-if="item.isPendingReview"
                      class="ktv-pending-tag"
                      data-ktv-pending-badge="1"
                    >
                      待核验
                    </span>
                  </div>
                  <div class="ktv-modal-raw-title" :title="item.video.title">
                    {{ item.video.title }}
                  </div>
                  <div class="ktv-modal-stats">
                    <span>
                      <svg class="ui-ico" viewBox="0 0 16 16" width="13" height="13" fill="currentColor" aria-hidden="true">
                        <path d="M4.5 3.2L13 8l-8.5 4.8V3.2z" />
                      </svg>
                      {{ formatCompactViews(item.video.views || 0) }} 播放
                    </span>
                    <span v-if="item.pubDate">
                      <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
                        <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
                        <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                      </svg>
                      {{ item.pubDate }}
                    </span>
                    <span v-if="item.dur">时长 {{ item.dur }}</span>
                  </div>
                </div>

                <div class="ktv-modal-item-side">
                  <a
                    class="ktv-modal-go-btn"
                    :href="item.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    :aria-label="`前往 B 站观看 ${item.video.title}`"
                    @click.stop
                  >
                    <span>去 B 站</span>
                    <svg class="ui-ico" viewBox="0 0 14 14" width="12" height="12" fill="none" aria-hidden="true">
                      <path d="M5.5 3H11v5.5M11 3L4 10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                    </svg>
                  </a>
                  <div class="ktv-modal-item-mini-acts">
                    <button
                      type="button"
                      class="ktv-foot-act-btn is-xs"
                      :data-ktv-user-hide="item.video.bvid"
                      :title="`仅在当前浏览器隐藏 ${item.video.bvid}`"
                      @click.stop="ktv.hideForUser(item.video.bvid)"
                    >
                      对我隐藏
                    </button>
                    <button
                      v-if="moderation.adminMode"
                      type="button"
                      class="ktv-foot-act-btn is-xs is-danger"
                      :data-ktv-admin-reject="item.video.bvid"
                      :title="getRejectButtonTitle(item.video.bvid)"
                      @click.stop="ktv.stageAdminReject(item.video.bvid)"
                    >
                      全站剔除
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <div class="ktv-report-row is-multi-foot">
              <div class="ktv-modal-foot-actions">
                <button
                  id="ktvModalHideBtn"
                  type="button"
                  class="ktv-foot-act-btn"
                  :data-ktv-user-hide="previewEntry.video.bvid"
                  :title="`仅在当前浏览器隐藏 ${previewEntry.video.bvid}`"
                  @click="ktv.hideForUser(previewEntry.video.bvid)"
                >
                  对我隐藏
                </button>
                <button
                  v-if="moderation.adminMode"
                  id="ktvModalRejectBtn"
                  type="button"
                  class="ktv-foot-act-btn is-danger"
                  :data-ktv-admin-reject="previewEntry.video.bvid"
                  :title="getRejectButtonTitle(previewEntry.video.bvid)"
                  @click="ktv.stageAdminReject(previewEntry.video.bvid)"
                >
                  全站剔除
                </button>
              </div>
              <a
                id="ktvModalReportLink"
                class="ktv-report-link"
                :href="previewEntry.reportUrl"
                target="_blank"
                rel="noopener noreferrer"
                :title="`反馈 ${previewEntry.video.bvid} 非 KTV 或信息有误`"
              >
                报错 / 非 KTV
              </a>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.ktv-pending-tag {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 3px;
  background: rgba(217, 119, 6, 0.16);
  color: #b45309;
  border: 1px solid rgba(217, 119, 6, 0.35);
  white-space: nowrap;
  flex-shrink: 0;
}

.ktv-trusted-tag {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 3px;
  background: rgba(16, 185, 129, 0.14);
  color: #047857;
  white-space: nowrap;
  flex-shrink: 0;
}

.ktv-modal-notice.is-pending {
  background: rgba(217, 119, 6, 0.12);
  border-color: rgba(217, 119, 6, 0.35);
  color: #92400e;
}

:global([data-theme="dark"]) .ktv-pending-tag {
  background: rgba(245, 158, 11, 0.2);
  color: #fcd34d;
  border-color: rgba(245, 158, 11, 0.42);
}

:global([data-theme="dark"]) .ktv-trusted-tag {
  background: rgba(52, 211, 153, 0.18);
  color: #6ee7b7;
}

:global([data-theme="dark"]) .ktv-modal-notice.is-pending {
  background: rgba(245, 158, 11, 0.16);
  border-color: rgba(245, 158, 11, 0.38);
  color: #fde68a;
}
</style>
