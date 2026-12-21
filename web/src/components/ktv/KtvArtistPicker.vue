<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { matchesMultiKeywords } from "@/domain/search";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore } from "@/stores/ktv";
import { useUiStore } from "@/stores/ui";
import KtvGapsPanel from "./KtvGapsPanel.vue";
import UnitCollage from "./UnitCollage.vue";

const catalog = useCatalogStore();
const ktv = useKtvStore();
const ui = useUiStore();

const searchInputRef = ref<HTMLInputElement | null>(null);
const BRANCHES = ["ALL", "JP", "DEV_IS", "ID", "EN"] as const;

const closeButton = ref<HTMLButtonElement | null>(null);
let opener: HTMLElement | null = null;

watch(
  () => ktv.pickerOpen,
  async (open) => {
    if (typeof document === "undefined") return;
    document.body.classList.toggle("ktv-picker-open", open);
    if (open) opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    await nextTick();
    if (open !== ktv.pickerOpen) return;
    if (open) {
      // 手机上保留列表空间，点搜索再弹出键盘。
      const target = window.matchMedia("(pointer: coarse)").matches || window.innerWidth < 768
        ? closeButton.value
        : searchInputRef.value;
      target?.focus({ preventScroll: true });
    } else if (ui.activeTab === "ktv") {
      const target = opener?.isConnected ? opener : document.querySelector<HTMLElement>("[data-ktv-picker-open]");
      target?.focus({ preventScroll: true });
      opener = null;
    }
  },
  { flush: "sync" }
);

onBeforeUnmount(() => document.body.classList.remove("ktv-picker-open"));

const hasActiveSelection = computed(() => Boolean(ui.ktvPerformer && ui.ktvPerformer !== "ALL"));

const showMemberFilters = computed(() => !ktv.pickerShowGaps && ktv.pickerSection !== "units");
const showMembersSection = computed(
  () => !ktv.pickerShowGaps && (ktv.pickerSection === "all" || ktv.pickerSection === "members")
);
const showUnitsSection = computed(
  () => !ktv.pickerShowGaps && (ktv.pickerSection === "all" || ktv.pickerSection === "units")
);

const searchPlaceholder = computed(() => {
  if (ktv.pickerShowGaps) return "搜歌名、译名或成员";
  if (ktv.pickerSection === "units") return "搜组合或成员";
  return ktv.pickerSection === "members" ? "搜成员或期数" : "搜成员或组合";
});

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
    <Transition name="picker">
      <div
        v-if="ktv.pickerOpen"
        id="ktvArtistPicker"
        class="ktv-artist-picker"
        role="dialog"
        aria-modal="true"
        aria-label="点歌台"
      >
        <div class="ktv-picker-shell">
          <header class="ktv-picker-header">
            <h2>点歌台</h2>
            <div class="ktv-picker-header-right">
              <button
                v-if="hasActiveSelection"
                type="button"
                class="ktv-picker-all-btn"
                data-ktv-picker-select="ALL"
                @click="ktv.selectPerformer('ALL')"
              >
                清除选择
              </button>
              <button
                type="button"
                ref="closeButton"
                class="ktv-picker-close-btn"
                data-ktv-picker-close="1"
                title="关闭 (Esc)"
                aria-label="关闭点歌台"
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
                  成员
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
                  组合
                </button>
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
                    :aria-label="searchPlaceholder"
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
                  <span>只看有字幕</span>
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
                  <h3 class="ktv-picker-sec-title">成员</h3>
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
                <div v-else class="empty-state ktv-picker-empty">没有匹配的成员</div>
              </section>

              <section v-if="showUnitsSection" class="ktv-picker-section" aria-label="组合与团体">
                <div class="ktv-picker-sec-head">
                  <h3 class="ktv-picker-sec-title">组合</h3>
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
                <div v-else class="empty-state ktv-picker-empty">没有匹配的组合</div>
              </section>
            </template>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.ktv-artist-picker {
  animation: none;
}
.picker-enter-active, .picker-leave-active {
  transition: opacity 140ms ease, transform 140ms ease;
}
.picker-enter-from, .picker-leave-to {
  opacity: 0;
  transform: translateY(12px);
}
.picker-leave-active {
  pointer-events: none;
}
.ktv-picker-header h2 {
  margin: 0;
  font-size: 1.15rem;
}
.ktv-picker-sec-tabs {
  padding: 0;
  gap: 0;
  border: 0;
  background: none;
}
.ktv-picker-sec-tab {
  min-height: 40px;
  padding: 0 14px;
  border-radius: 0;
  border-bottom: 2px solid transparent;
}
.ktv-picker-sec-tab.active {
  border-color: var(--accent);
  background: none;
  color: var(--ink);
  box-shadow: none;
}
.ktv-picker-member-grid {
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr));
  gap: 0 24px;
}
.ktv-artist-card {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 3px 12px;
  text-align: left;
  padding: 14px 6px;
  border: 0;
  border-bottom: 1px solid var(--line);
  border-radius: 0;
  box-shadow: none;
  transform: none;
}
.ktv-artist-card:hover, .ktv-artist-card.is-selected {
  background: var(--surface-2);
}
.ktv-artist-card.is-selected {
  box-shadow: inset 3px 0 var(--accent);
}
.ktv-artist-av-wrap, .ktv-artist-foot {
  grid-row: 1 / 3;
}
.ktv-artist-av-wrap {
  grid-column: 1;
}
.ktv-artist-card :deep(.av-karaoke) {
  width: 48px;
  height: 48px;
  box-shadow: none;
}
.ktv-artist-name, .ktv-artist-sub {
  grid-column: 2;
  text-align: left;
}
.ktv-artist-name { align-self: end; }
.ktv-artist-sub { align-self: start; }
.ktv-artist-foot {
  grid-column: 3;
  flex-direction: column-reverse;
  align-items: end;
  gap: 3px;
  margin: 0;
  padding: 0;
  border: 0;
}
.ktv-artist-count.has-songs {
  padding: 0;
  background: none;
  color: var(--ink);
}
@media (max-width: 720px) {
  .ktv-picker-sec-tabs {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
  }
  .ktv-picker-sec-tab { min-width: 0; padding: 0; }
  .ktv-picker-controls-top { gap: 6px; }
  .ktv-picker-search-wrap { min-width: 0; }
  .ktv-picker-only-btn { padding-inline: 8px; }
  .ktv-picker-member-grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
  .picker-enter-active, .picker-leave-active { transition: none; }
}
</style>
