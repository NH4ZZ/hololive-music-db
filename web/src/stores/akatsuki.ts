import { computed, ref } from "vue";
import { defineStore } from "pinia";
import { filterAkatsukiSongs, type SongTypeFilter } from "@/domain/ranking/filter";
import type { SongSortKey } from "@/domain/ranking/sort";
import type { AkatsukiMember } from "@/types";
import { useCatalogStore } from "./catalog";

export const useAkatsukiStore = defineStore("akatsuki", () => {
  const catalog = useCatalogStore();

  const memberId = ref("ALL");
  const type = ref<SongTypeFilter>("ALL");
  const sort = ref<SongSortKey>("views_desc");
  const search = ref("");

  const stats = computed(() => catalog.music?.akatsuki?.stats ?? null);
  const members = computed<AkatsukiMember[]>(() => catalog.music?.akatsuki?.members ?? []);
  const membersById = computed(() => new Map(members.value.map((m) => [m.id, m])));

  const filteredSongs = computed(() =>
    filterAkatsukiSongs(catalog.indexedAkatsukiSongs, {
      memberId: memberId.value,
      type: type.value,
      search: search.value,
      sort: sort.value,
    })
  );

  return {
    memberId,
    type,
    sort,
    search,
    stats,
    members,
    membersById,
    filteredSongs,
  };
});
