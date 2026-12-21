<script setup lang="ts">
import { computed } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";
import { useStageStore } from "@/stores/stage";

const catalog = useCatalogStore();
const membersStore = useMembersStore();
const stage = useStageStore();

const debutChips = computed(() =>
  stage.anniversaries.debutHits.map(({ member, years }) => {
    const name = member.zhName || member.name;
    return {
      id: member.id,
      name,
      years,
      avatar: catalog.getMemberAvatarUrl(member.id),
      color: catalog.getMemberColor(member.id) || "var(--accent)",
    };
  })
);

const songChips = computed(() =>
  stage.anniversaries.exactSongHits.map((song) => ({
    id: song.id,
    year: (song.publishDate || "").slice(0, 4),
    title: song.title,
    url: `https://www.youtube.com/watch?v=${encodeURIComponent(song.id)}`,
  }))
);
</script>

<template>
  <div v-if="stage.hasAnniversaries" id="vbAnnivStrip" class="vb-anniv-strip">
    <div class="vb-anniv-left">
      <span class="vb-anniv-date">
        {{ stage.anniversaries.month }}月{{ stage.anniversaries.day }}日
      </span>
      <div class="vb-anniv-items">
        <button
          v-for="item in debutChips"
          :key="`debut-${item.id}`"
          type="button"
          class="vb-anniv-chip"
          :data-open-member="item.id"
          @click="membersStore.openMember(item.id, 'solo')"
        >
          <AvatarBadge
            :url="item.avatar"
            :label="item.name"
            :color="item.color"
            size-class="av-chip"
          />
          <span>{{ item.name }} 出道 {{ item.years }} 周年</span>
        </button>

        <a
          v-for="s in songChips"
          :key="`song-${s.id}`"
          class="vb-anniv-chip"
          :href="s.url"
          target="_blank"
          rel="noopener noreferrer"
        >
          <span class="vb-anniv-year">{{ s.year }}</span>
          <span class="vb-anniv-title">{{ s.title }}</span>
        </a>
      </div>
    </div>

    <button
      type="button"
      class="vb-anniv-close"
      aria-label="关闭纪念条"
      title="关闭"
      @click="stage.dismissAnniversary()"
    >
      <svg viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">
        <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
      </svg>
    </button>
  </div>
</template>

<style scoped>
.vb-anniv-items, .vb-anniv-title { min-width: 0; }
.vb-anniv-close { flex: none; }
@media (max-width: 740px) {
  .vb-anniv-left { flex-wrap: nowrap; }
  .vb-anniv-date { flex: none; }
  .vb-anniv-items {
    flex-wrap: nowrap;
    overflow-x: auto;
    scroll-snap-type: x proximity;
    scrollbar-width: none;
  }
  .vb-anniv-chip {
    flex: none;
    max-width: 95%;
    scroll-snap-align: start;
  }
}
</style>
