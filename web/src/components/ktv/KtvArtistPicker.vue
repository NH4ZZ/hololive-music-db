<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onUnmounted, ref, watch } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { matchesMultiKeywords } from "@/domain/search";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import { useUiStore } from "@/stores/ui";
import KtvGapsPanel from "./KtvGapsPanel.vue";
import UnitCollage from "./UnitCollage.vue";

const catalog = useCatalogStore();
const moderation = useModerationStore();
const ktv = useKtvStore();
const ui = useUiStore();

const searchInputRef = ref<HTMLInputElement | null>(null);
const BRANCHES = ["ALL", "JP", "DEV_IS", "ID", "EN"] as const;

let focusTimer: ReturnType<typeof setTimeout> | null = null;

function clearBodyPickerOpen(): void {
  if (focusTimer) {
    clearTimeout(focusTimer);
    focusTimer = null;
  }
  if (typeof document !== "undefined") {
    document.body.classList.remove("ktv-picker-open");
  }
}

watch(
  () => ktv.pickerOpen,
  (open) => {
    if (typeof document !== "undefined") {
      document.body.classList.toggle("ktv-picker-open", open);
    }
    if (focusTimer) {
      clearTimeout(focusTimer);
      focusTimer = null;
    }
    if (open && typeof window !== "undefined" && window.innerWidth >= 768) {
      void nextTick(() => {
        focusTimer = setTimeout(() => {
          searchInputRef.value?.focus();
        }, 20);
      });
    }
  },
  { immediate: true, flush: "sync" }
);

onBeforeUnmount(clearBodyPickerOpen);
onUnmounted(clearBodyPickerOpen);

const membersCount = computed(() => catalog.indexedMembers.length);
const withKtvMembersCount = computed(() => ktv.performerCounts.singerCountMap.size);
const unitsCount = computed(() => ktv.performerCounts.unitCountMap.size);
const hasActiveSelection = computed(() => Boolean(ui.ktvPerformer && ui.ktvPerformer !== "ALL"));

const showMemberFilters = computed(() => !ktv.pickerShowGaps && ktv.pickerSection !== "units");
const showMembersSection = computed(
  () => !ktv.pickerShowGaps && (ktv.pickerSection === "all" || ktv.pickerSection === "members")
);
const showUnitsSection = computed(
  () => !ktv.pickerShowGaps && (ktv.pickerSection === "all" || ktv.pickerSection === "units")
);

const searchPlaceholder = computed(() =>
  ktv.pickerShowGaps
    ? "搜缺口歌名、中文译名或成员名"
    : "搜中文名、日/英文名、期数或组合名（如 星街 / Startend / holoX）"
);

const filteredMembers = computed(() => {
  const singerCountMap = ktv.performerCounts.singerCountMap;
  const q = (ktv.pickerSearch || "").trim().toLowerCase();
  return catalog.indexedMembers
    .filter((m) => {
      if (ktv.pickerBranch !== "ALL" && m.branch !== ktv.pickerBranch) return false;
      if (ktv.pickerStatus !== "ALL" && m.status !== ktv.pickerStatus) return false;
      const cnt = singerCountMap.get(m.id) || 0;
      if (ktv.pickerOnlyWithKtv && cnt === 0) return false;
      if (q) {
        const hay = `${m.zhName || ""} ${m.name || ""} ${m.id || ""} ${m.gen || ""} ${m.branch || ""}`.toLowerCase();
        if (!matchesMultiKeywords(hay, q)) return false;
      }
      return true;
    })
    .sort((a, b) => {
      const ca = singerCountMap.get(a.id) || 0;
      const cb = singerCountMap.get(b.id) || 0;
      if (cb !== ca) return cb - ca;
      return (a.name || a.id).localeCompare(b.name || b.id, "en");
    })
    .map((m) => {
      const cnt = singerCountMap.get(m.id) || 0;
      const zh = m.zhName || m.name || m.id;
      const subName = m.zhName && m.name && m.zhName !== m.name ? m.name : m.gen || m.branch || "";
      return {
        member: m,
        key: `member:${m.id}`,
        cnt,
        zh,
        subName,
        color: catalog.getMemberColor(m.id),
        avatarUrl: catalog.getMemberAvatarUrl(m.id),
        isGrad: m.status === "graduated",
      };
    });
});

const filteredUnits = computed(() => {
  const unitCountMap = ktv.performerCounts.unitCountMap;
  const unitMembersMap = catalog.avatars.unitMembers || {};
  const q = (ktv.pickerSearch || "").trim().toLowerCase();

  const allUnits = Array.from(unitCountMap.keys()).sort(
    (a, b) => (unitCountMap.get(b) || 0) - (unitCountMap.get(a) || 0) || a.localeCompare(b, "zh")
  );

  return allUnits
    .filter((unit) => {
      if (!q) return true;
      const uMembers = (unitMembersMap[unit] || [])
        .map((mid) => {
          const m = catalog.membersById.get(mid);
          return m ? `${m.zhName || ""} ${m.name || ""}` : mid;
        })
        .join(" ");
      return matchesMultiKeywords(`${unit} ${uMembers}`.toLowerCase(), q);
    })
    .map((unit) => {
      const uMembers = (unitMembersMap[unit] || [])
        .map((mid) => {
          const m = catalog.membersById.get(mid);
          return m ? m.zhName || m.name : mid;
        })
        .filter(Boolean);
      const memberSummary = uMembers.length
        ? uMembers.slice(0, 5).join(" / ") + (uMembers.length > 5 ? " 等" : "")
        : catalog.getUnitLogoUrl(unit)
          ? "官方企划 / 组合频道"
          : "Hololive 组合 / 团体";
      return {
        unit,
        key: `unit:${unit}`,
        cnt: unitCountMap.get(unit) || 0,
        memberSummary,
      };
    });
});
</script>

<template>
  <Teleport to="body">
    <div
      v-if="ktv.pickerOpen"
      id="ktvArtistPicker"
      class="ktv-artist-picker"
      role="dialog"
      aria-modal="true"
      aria-label="点歌台 · 选择演唱者或团体"
    >
      <div class="ktv-picker-shell">
        <header class="ktv-picker-header">
          <div class="ktv-picker-header-left">
            <button
              type="button"
              class="ktv-picker-back-btn"
              data-ktv-picker-close="1"
              @click="ktv.closePicker()"
            >
              <svg viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
                <path d="M10.5 3.5L5.5 8l5 4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
              <span>返回 KTV 列表</span>
            </button>
            <div class="ktv-picker-heading">
              <h2>点歌台 · 选择演唱者 / 团体</h2>
              <span class="ktv-picker-heading-sub">
                {{ withKtvMembersCount }}/{{ membersCount }} 位成员有收录 · {{ unitsCount }} 组团体 · 共 {{ moderation.visibleKtvVideos.length }} 条字幕
              </span>
            </div>
          </div>
          <div class="ktv-picker-header-right">
            <button
              v-if="hasActiveSelection"
              type="button"
              class="ktv-picker-all-btn"
              data-ktv-picker-select="ALL"
              @click="ktv.selectPerformer('ALL')"
            >
              查看全部曲目
            </button>
            <button
              type="button"
              class="ktv-picker-close-btn"
              data-ktv-picker-close="1"
              title="关闭 (Esc)"
              aria-label="关闭艺人选择界面"
              @click="ktv.closePicker()"
            >
              ×
            </button>
          </div>
        </header>

        <div class="ktv-picker-controls">
          <div class="ktv-picker-controls-top">
            <div class="ktv-picker-sec-tabs" role="tablist" aria-label="艺人分区与热门缺口">
              <button
                type="button"
                class="ktv-picker-sec-tab"
                :class="{ active: !ktv.pickerShowGaps && ktv.pickerSection === 'all' }"
                data-ktv-picker-sec="all"
                role="tab"
                :aria-selected="!ktv.pickerShowGaps && ktv.pickerSection === 'all'"
                @click="ktv.setPickerSection('all')"
              >
                全部
              </button>
              <button
                type="button"
                class="ktv-picker-sec-tab"
                :class="{ active: !ktv.pickerShowGaps && ktv.pickerSection === 'members' }"
                data-ktv-picker-sec="members"
                role="tab"
                :aria-selected="!ktv.pickerShowGaps && ktv.pickerSection === 'members'"
                @click="ktv.setPickerSection('members')"
              >
                个人主播 ({{ membersCount }})
              </button>
              <button
                type="button"
                class="ktv-picker-sec-tab"
                :class="{ active: !ktv.pickerShowGaps && ktv.pickerSection === 'units' }"
                data-ktv-picker-sec="units"
                role="tab"
                :aria-selected="!ktv.pickerShowGaps && ktv.pickerSection === 'units'"
                @click="ktv.setPickerSection('units')"
              >
                组合 / 团体 ({{ unitsCount }})
              </button>
              <!-- 冻结约束：「热门缺口」从主列表右侧切换栏移出，保留在点歌台入口与视图内 -->
              <button
                type="button"
                class="ktv-picker-sec-tab"
                :class="{ active: ktv.pickerShowGaps }"
                data-ktv-picker-gaps="1"
                role="tab"
                :aria-selected="ktv.pickerShowGaps"
                @click="ktv.openPickerGaps()"
              >
                热门缺口
              </button>
            </div>

            <div class="ktv-picker-top-right">
              <div class="ktv-picker-search-wrap">
                <svg class="search-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
                  <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7" />
                  <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
                </svg>
                <input
                  id="ktvPickerSearchInput"
                  ref="searchInputRef"
                  v-model="ktv.pickerSearch"
                  type="search"
                  :placeholder="searchPlaceholder"
                  autocomplete="off"
                />
              </div>

              <button
                v-if="showMemberFilters"
                type="button"
                class="ktv-picker-only-btn"
                :class="{ active: ktv.pickerOnlyWithKtv }"
                data-ktv-picker-only-ktv="1"
                :aria-pressed="ktv.pickerOnlyWithKtv"
                @click="ktv.togglePickerOnlyWithKtv()"
              >
                <span class="ktv-picker-only-switch" aria-hidden="true" />
                <span>仅看有 KTV ({{ withKtvMembersCount }})</span>
              </button>
            </div>
          </div>

          <div v-if="showMemberFilters" id="ktvPickerMemberFilters" class="ktv-picker-filter-bar">
            <div class="ktv-picker-pill-group" role="group" aria-label="按分部筛选">
              <button
                v-for="b in BRANCHES"
                :key="b"
                type="button"
                class="ktv-picker-pill"
                :class="{ active: ktv.pickerBranch === b }"
                :data-ktv-picker-branch="b"
                @click="ktv.pickerBranch = b"
              >
                {{ b === "ALL" ? "全部分部" : b }}
              </button>
            </div>
            <span class="ktv-picker-divider" aria-hidden="true" />
            <div class="ktv-picker-pill-group" role="group" aria-label="按在籍状态筛选">
              <button
                type="button"
                class="ktv-picker-pill"
                :class="{ active: ktv.pickerStatus === 'ALL' }"
                data-ktv-picker-status="ALL"
                @click="ktv.pickerStatus = 'ALL'"
              >
                全部状态
              </button>
              <button
                type="button"
                class="ktv-picker-pill"
                :class="{ active: ktv.pickerStatus === 'active' }"
                data-ktv-picker-status="active"
                @click="ktv.pickerStatus = 'active'"
              >
                在籍
              </button>
              <button
                type="button"
                class="ktv-picker-pill"
                :class="{ active: ktv.pickerStatus === 'graduated' }"
                data-ktv-picker-status="graduated"
                @click="ktv.pickerStatus = 'graduated'"
              >
                已毕业
              </button>
            </div>
          </div>
        </div>

        <div id="ktvPickerBody" class="ktv-picker-body">
          <KtvGapsPanel v-if="ktv.pickerShowGaps" />

          <template v-else>
            <section v-if="showMembersSection" class="ktv-picker-section" aria-label="个人主播">
              <div class="ktv-picker-sec-head">
                <h3 class="ktv-picker-sec-title">个人主播</h3>
                <span class="ktv-picker-sec-count">{{ filteredMembers.length }} 位</span>
              </div>
              <div v-if="filteredMembers.length > 0" class="ktv-picker-member-grid">
                <button
                  v-for="item in filteredMembers"
                  :key="item.key"
                  type="button"
                  class="ktv-artist-card"
                  :class="{ 'is-selected': ui.ktvPerformer === item.key, 'is-empty': item.cnt === 0 }"
                  :data-ktv-picker-select="item.key"
                  :style="item.color ? { '--card-accent': item.color } : undefined"
                  @click="ktv.selectPerformer(item.key)"
                >
                  <div class="ktv-artist-av-wrap">
                    <AvatarBadge
                      :url="item.avatarUrl"
                      :label="item.zh"
                      :color="item.color"
                      size-class="av-karaoke"
                    />
                    <span v-if="item.isGrad" class="ktv-artist-grad-dot" title="已毕业">毕</span>
                  </div>
                  <div class="ktv-artist-name" :title="item.zh">{{ item.zh }}</div>
                  <div class="ktv-artist-sub" :title="item.subName">{{ item.subName }}</div>
                  <div class="ktv-artist-foot">
                    <span class="ktv-artist-branch">{{ item.member.branch || "" }}</span>
                    <span class="ktv-artist-count" :class="{ 'has-songs': item.cnt > 0 }">
                      {{ item.cnt > 0 ? `${item.cnt} 首` : "暂无" }}
                    </span>
                  </div>
                </button>
              </div>
              <div v-else class="empty-state ktv-picker-empty">没有符合当前条件的个人主播</div>
            </section>

            <section v-if="showUnitsSection" class="ktv-picker-section" aria-label="组合与团体">
              <div class="ktv-picker-sec-head">
                <h3 class="ktv-picker-sec-title">组合 / 团体</h3>
                <span class="ktv-picker-sec-count">{{ filteredUnits.length }} 组</span>
              </div>
              <div v-if="filteredUnits.length > 0" class="ktv-picker-unit-grid">
                <button
                  v-for="u in filteredUnits"
                  :key="u.key"
                  type="button"
                  class="ktv-unit-card"
                  :class="{ 'is-selected': ui.ktvPerformer === u.key }"
                  :data-ktv-picker-select="u.key"
                  @click="ktv.selectPerformer(u.key)"
                >
                  <UnitCollage :unit-name="u.unit" size-class="is-lg" />
                  <div class="ktv-unit-card-info">
                    <div class="ktv-unit-card-name" :title="u.unit">{{ u.unit }}</div>
                    <div class="ktv-unit-card-members" :title="u.memberSummary">{{ u.memberSummary }}</div>
                    <div class="ktv-unit-card-meta">
                      <span class="ktv-artist-count has-songs">{{ u.cnt }} 首 KTV</span>
                    </div>
                  </div>
                </button>
              </div>
              <div v-else class="empty-state ktv-picker-empty">没有符合当前条件的组合或团体</div>
            </section>
          </template>
        </div>
      </div>
    </div>
  </Teleport>
</template>
