<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useSlidingIndicator } from "@/composables/useSlidingIndicator";
import { formatCompactViews } from "@/domain/format";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";
import { useUiStore } from "@/stores/ui";
import MemberProfileBand from "./MemberProfileBand.vue";
import MemberSongPanel from "./MemberSongPanel.vue";
import CollabPartnerBar from "@/components/stage/CollabPartnerBar.vue";

const catalog = useCatalogStore();
const membersStore = useMembersStore();
const ui = useUiStore();

const modeBarRef = ref<HTMLElement | null>(null);
const modeIndicatorRef = ref<HTMLElement | null>(null);
const { sync } = useSlidingIndicator(modeBarRef, modeIndicatorRef, ".member-mode-tab.active");

const member = computed(() => membersStore.selectedMember);
const isCollabPage = computed(() => membersStore.memberViewMode === "collab");
const memberColor = computed(() =>
  member.value ? catalog.getMemberColor(member.value.id) : ""
);

watch(
  [member, memberColor, () => ui.activeTab],
  ([m, color, tab]) => {
    if (tab === "members" && m) {
      ui.setPageStageAccent(color);
    } else {
      ui.setPageStageAccent("");
    }
  },
  { immediate: true }
);

watch(
  () => [membersStore.memberViewMode, membersStore.selectedMemberId],
  () => sync(false),
  { immediate: true }
);

function onQuickSelect(e: Event): void {
  const mid = (e.target as HTMLSelectElement).value;
  if (mid) membersStore.openMember(mid, "solo");
}

function onResize(): void {
  sync(true);
}

onMounted(() => {
  window.addEventListener("resize", onResize);
  sync(true);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", onResize);
  ui.setPageStageAccent("");
});
</script>

<template>
  <div
    v-if="member"
    id="memberDetail"
    class="member-detail"
    :style="memberColor ? { '--member-color': memberColor } : undefined"
  >
    <div class="detail-top-bar">
      <button
        id="backToMembersBtn"
        class="back-link-btn"
        type="button"
        aria-label="返回成员列表"
        @click="membersStore.backToDirectory()"
      >
        <svg viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
          <path d="M10.5 3.5L5.5 8l5 4.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <span>成员</span>
      </button>

      <select
        id="quickMemberSelect"
        class="member-switcher"
        aria-label="切换成员"
        :value="member.id"
        @change="onQuickSelect"
      >
        <optgroup
          v-for="[branchName, list] in membersStore.membersGroupedByBranch"
          :key="branchName"
          :label="`Hololive ${branchName}`"
        >
          <option v-for="m in list" :key="m.id" :value="m.id">
            {{ m.zhName && m.zhName !== m.name ? `${m.zhName} / ${m.name}` : m.name }} ({{ m.soloCount }})
          </option>
        </optgroup>
      </select>
    </div>

    <MemberProfileBand :member="member" />

    <div id="memberModeBar" ref="modeBarRef" class="member-mode-bar" role="tablist" aria-label="成员作品分类">
      <span id="memberModeIndicator" ref="modeIndicatorRef" class="tab-indicator" aria-hidden="true" />
      <button
        id="backToMemberSoloBtn"
        class="member-mode-tab"
        :class="{ active: !isCollabPage }"
        type="button"
        role="tab"
        :aria-selected="!isCollabPage"
        @click="membersStore.memberViewMode = 'solo'"
      >
        <svg class="ui-ico" viewBox="0 0 16 16" width="15" height="15" fill="none" aria-hidden="true">
          <circle cx="8" cy="5.2" r="2.7" stroke="currentColor" stroke-width="1.6" />
          <path d="M3.2 13.5c.6-2.5 2.4-3.7 4.8-3.7s4.2 1.2 4.8 3.7" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
        <span>单人榜</span>
        <span id="memberSoloModeCount" class="mode-count">{{ member.soloCount }}</span>
      </button>

      <button
        id="openMemberCollabPageBtn"
        class="member-mode-tab"
        :class="{ active: isCollabPage }"
        type="button"
        role="tab"
        :aria-selected="isCollabPage"
        @click="membersStore.memberViewMode = 'collab'"
      >
        <svg class="ui-ico" viewBox="0 0 18 16" width="16" height="15" fill="none" aria-hidden="true">
          <circle cx="6.2" cy="5.4" r="2.3" stroke="currentColor" stroke-width="1.5" />
          <circle cx="12.2" cy="5.8" r="2" stroke="currentColor" stroke-width="1.5" />
          <path d="M2.2 13.4c.5-2.1 1.9-3.2 4-3.2s3.5 1.1 4 3.2M10.8 10.6c1.9.1 3.3 1.1 3.8 2.8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
        </svg>
        <span>合作曲</span>
        <span id="memberCollabEntryMeta" class="mode-count">{{ membersStore.allMemberCollabs.length }}</span>
      </button>
    </div>

    <!-- 视图 1：成员单人榜 -->
    <div v-if="!isCollabPage" id="memberSoloPage">
      <MemberSongPanel
        list-id="memberSoloList"
        count-hint-id="memberSoloCountHint"
        search-input-id="memberSongSearch"
        ktv-select-id="memberSoloKtvFilter"
        sort-select-id="memberSoloSort"
        search-placeholder="搜歌名"
        :empty-text="membersStore.archivedAll.length > 0 ? '原频道已下架，下方有站外补档' : '暂无单人曲'"
        :count-hint="membersStore.soloCountHint"
        :subtype="membersStore.soloSubtype"
        :search="membersStore.soloSearch"
        :ktv-filter="membersStore.soloKtv"
        :sort="membersStore.soloSort"
        :songs="membersStore.soloCollapsed.items"
        :group-map="membersStore.soloCollapsed.groupMap"
        :hide-self-member-id="member.id"
        @update:subtype="membersStore.soloSubtype = $event"
        @update:search="membersStore.soloSearch = $event"
        @update:ktv-filter="membersStore.soloKtv = $event"
        @update:sort="membersStore.soloSort = $event"
      />

      <!-- 站外补档 -->
      <div
        id="memberArchiveSection"
        class="archive-section"
        :class="{ hidden: membersStore.archivedFiltered.length === 0 }"
      >
        <div class="archive-header">
          <div class="archive-header-left">
            <svg class="ui-ico archive-ico" viewBox="0 0 18 18" width="18" height="18" fill="none" aria-hidden="true">
              <rect x="2.5" y="3.5" width="13" height="3" rx="0.8" stroke="currentColor" stroke-width="1.5" />
              <path d="M3.8 6.5v7.2a1.3 1.3 0 0 0 1.3 1.3h7.8a1.3 1.3 0 0 0 1.3-1.3V6.5M7.2 10h3.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
            </svg>
            <h3>站外补档</h3>
          </div>
          <span id="memberArchiveCount" class="badge badge-bili">
            {{ membersStore.archivedFiltered.length }} 首
          </span>
        </div>

        <div id="memberArchiveList" class="archive-list">
          <article
            v-for="(a, idx) in membersStore.archivedFiltered"
            :key="`${a.url}-${idx}`"
            class="archive-row"
          >
            <div class="archive-info">
              <div class="archive-title-line">
                <a class="archive-title" :href="a.url" target="_blank" rel="noopener noreferrer">
                  {{ a.title }}
                </a>
              </div>
              <span v-if="a.zhTitle" class="song-zh-line">{{ a.zhTitle }}</span>
              <div class="meta-tags">
                <span class="badge badge-bili">{{ a.platform || "Bilibili" }}</span>
                <span v-if="a.type === 'original'" class="badge badge-original">原创</span>
                <span v-else class="badge badge-cover">翻唱</span>
              </div>
            </div>
            <a
              class="archive-jump-btn"
              :href="a.url"
              target="_blank"
              rel="noopener noreferrer"
              :aria-label="`前往 ${a.platform || 'Bilibili'} 观看`"
            >
              <svg class="ui-ico" viewBox="0 0 14 14" width="12" height="12" fill="none" aria-hidden="true">
                <path d="M5.5 3H3a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V8.5M8 2h4v4M12 2L6.5 7.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </a>
          </article>
        </div>
      </div>
    </div>

    <!-- 视图 2：独立合作作品专页 -->
    <div v-else id="memberCollabPage" class="member-collab-page">
      <div id="memberCollabPageTitle" class="sr-only">
        {{ member.zhName || member.name }} 合作作品
      </div>
      <div id="memberCollabPageStats" class="collab-inline-stats">
        <span>合作 <strong>{{ membersStore.collabStats.total }}</strong></span>
        <span>原创 <strong>{{ membersStore.collabStats.original }}</strong></span>
        <span>翻唱 <strong>{{ membersStore.collabStats.cover }}</strong></span>
        <span>累计播放 <strong>{{ formatCompactViews(membersStore.collabStats.totalViews) }}</strong></span>
      </div>

      <CollabPartnerBar />

      <MemberSongPanel
        list-id="memberCollabList"
        count-hint-id="memberCollabCountHint"
        search-input-id="memberCollabSearch"
        ktv-select-id="memberCollabKtvFilter"
        sort-select-id="memberCollabSort"
        search-placeholder="搜合作曲"
        empty-text="暂无匹配合作曲"
        :count-hint="membersStore.collabCountHint"
        :subtype="membersStore.collabSubtype"
        :search="membersStore.collabSearch"
        :ktv-filter="membersStore.collabKtv"
        :sort="membersStore.collabSort"
        :songs="membersStore.collabDisplayedSongs"
        :group-map="membersStore.collabCollapsed.groupMap"
        @update:subtype="membersStore.collabSubtype = $event"
        @update:search="membersStore.collabSearch = $event"
        @update:ktv-filter="membersStore.collabKtv = $event"
        @update:sort="membersStore.collabSort = $event"
      />
    </div>
  </div>
</template>
