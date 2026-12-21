<script setup lang="ts">
import { computed, ref, watch } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { useDebouncedInput } from "@/composables/useDebouncedInput";
import { formatCompactViews } from "@/domain/format";
import type { MemberSortKey } from "@/domain/ranking/sort";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";

const catalog = useCatalogStore();
const membersStore = useMembersStore();

const localSearch = ref(membersStore.memberSearch);
watch(
  () => membersStore.memberSearch,
  (v) => {
    if (v !== localSearch.value) localSearch.value = v;
  }
);

const { onInput, onCompositionStart, onCompositionEnd } = useDebouncedInput((val) => {
  membersStore.memberSearch = val;
}, 150);

function handleInput(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onInput(e);
}

function handleCompositionEnd(e: Event): void {
  localSearch.value = (e.target as HTMLInputElement | null)?.value ?? "";
  onCompositionEnd(e);
}

/** 一次性收敛每张成员卡片的头像、配色与补档计数，避免模板内重复查询 */
const memberCards = computed(() =>
  membersStore.filteredMembers.map((m) => ({
    member: m,
    primary: m.zhName || m.name,
    secondary: m.zhName && m.zhName !== m.name ? m.name : m.gen || "",
    color: catalog.getMemberColor(m.id),
    avatar: catalog.getMemberAvatarUrl(m.id),
    archivedCount: catalog.getMemberArchivedSongs(m.id).length,
  }))
);
</script>

<template>
  <div id="memberDirectory">
    <div class="toolbar">
      <div class="search-wrap">
        <svg class="search-ico" viewBox="0 0 18 18" width="16" height="16" fill="none" aria-hidden="true">
          <circle cx="8" cy="8" r="5.5" stroke="currentColor" stroke-width="1.7" />
          <path d="M12.2 12.2L15.8 15.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
        </svg>
        <input
          id="memberSearch"
          type="search"
          :value="localSearch"
          placeholder="搜成员或期数"
          autocomplete="off"
          @input="handleInput"
          @compositionstart="onCompositionStart"
          @compositionend="handleCompositionEnd"
        />
      </div>

      <div class="filter-group">
        <select
          id="memberBranchFilter"
          aria-label="成员分部筛选"
          :value="membersStore.memberBranch"
          @change="membersStore.memberBranch = ($event.target as HTMLSelectElement).value"
        >
          <option value="ALL">全部分部</option>
          <option value="JP">JP</option>
          <option value="DEV_IS">DEV_IS</option>
          <option value="ID">ID</option>
          <option value="EN">EN</option>
        </select>

        <select
          id="memberStatusFilter"
          aria-label="在籍状态筛选"
          :value="membersStore.memberStatus"
          @change="membersStore.memberStatus = ($event.target as HTMLSelectElement).value"
        >
          <option value="ALL">全部状态</option>
          <option value="active">在籍</option>
          <option value="graduated">已毕业</option>
        </select>

        <select
          id="memberSortFilter"
          aria-label="成员排序方式"
          :value="membersStore.memberSort"
          @change="membersStore.memberSort = ($event.target as HTMLSelectElement).value as MemberSortKey"
        >
          <option value="views_desc">播放最多</option>
          <option value="count_desc">曲目最多</option>
          <option value="gen">按期数</option>
        </select>
      </div>
    </div>

    <div id="memberGrid" class="member-grid">
      <div v-if="memberCards.length === 0" class="empty-state">
        未找到匹配的 Hololive 成员。
      </div>
      <button
        v-for="card in memberCards"
        :key="card.member.id"
        type="button"
        class="member-card"
        :data-open-member="card.member.id"
        :style="card.color ? { '--member-color': card.color } : undefined"
        @click="membersStore.openMember(card.member.id, 'solo')"
      >
        <div class="member-card-top">
          <AvatarBadge
            :url="card.avatar"
            :label="card.primary"
            :color="card.color"
            size-class="av-card"
          />
          <div class="member-names">
            <div class="member-primary-name">{{ card.primary }}</div>
            <div class="member-secondary-name">{{ card.secondary }}</div>
          </div>
        </div>
        <div class="member-card-meta">
          <span class="badge badge-branch">{{ card.member.gen }}</span>
          <span v-if="card.member.status === 'graduated'" class="badge badge-grad">已毕业</span>
          <span v-if="card.archivedCount > 0" class="badge badge-bili">
            补档 {{ card.archivedCount }}
          </span>
        </div>
        <div class="member-card-stats">
          <span>
            单人 {{ card.member.soloCount }} 首（原 {{ card.member.soloOriginalCount }} / 翻
            {{ card.member.soloCoverCount }}）
          </span>
          <strong>{{ formatCompactViews(card.member.soloViews) }}</strong>
        </div>
      </button>
    </div>
  </div>
</template>
