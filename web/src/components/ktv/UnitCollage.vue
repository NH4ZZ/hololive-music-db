<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useCatalogStore } from "@/stores/catalog";

const props = withDefaults(
  defineProps<{
    unitName: string;
    sizeClass?: "is-xs" | "is-lg";
  }>(),
  {
    sizeClass: "is-lg",
  }
);

const catalog = useCatalogStore();
const logoFailed = ref(false);
const failedTiles = reactive<Record<string, boolean>>({});

watch(
  () => props.unitName,
  () => {
    logoFailed.value = false;
    for (const k of Object.keys(failedTiles)) {
      delete failedTiles[k];
    }
  }
);

function getMonogram(label: string): string {
  const s = String(label || "").trim();
  if (!s) return "H";
  return (Array.from(s)[0] ?? "H").toUpperCase();
}

const logoUrl = computed(() => catalog.getUnitLogoUrl(props.unitName));

interface CollageTile {
  id: string;
  url: string;
  monogram: string;
  color: string;
}

const collageTiles = computed<CollageTile[]>(() => {
  if (logoUrl.value) return [];
  const memberIds = catalog.avatars.unitMembers?.[props.unitName] ?? [];
  const tiles: CollageTile[] = [];
  for (const mid of memberIds.slice(0, 4)) {
    const url = catalog.getMemberAvatarUrl(mid);
    const member = catalog.membersById.get(mid);
    if (!url && !member) continue;
    const label = member ? member.zhName || member.name : props.unitName;
    tiles.push({
      id: mid,
      url,
      monogram: getMonogram(label),
      color: catalog.getMemberColor(mid),
    });
  }
  return tiles;
});

const collageCountClass = computed(() => `collage-${Math.min(collageTiles.value.length, 4)}`);
</script>

<template>
  <span
    v-if="logoUrl"
    class="ktv-unit-visual is-logo"
    :class="sizeClass"
    aria-hidden="true"
  >
    <img
      v-if="!logoFailed"
      :src="logoUrl"
      alt=""
      loading="lazy"
      referrerpolicy="no-referrer"
      @error="logoFailed = true"
    />
    <span class="av-fallback">{{ getMonogram(unitName) }}</span>
  </span>

  <span
    v-else-if="collageTiles.length > 0"
    class="ktv-unit-visual is-collage"
    :class="[collageCountClass, sizeClass]"
    aria-hidden="true"
  >
    <span
      v-for="tile in collageTiles"
      :key="tile.id"
      class="ktv-collage-tile"
      :style="tile.color ? { '--av-color': tile.color } : undefined"
    >
      <span class="av-fallback">{{ tile.monogram }}</span>
      <img
        v-if="tile.url && !failedTiles[tile.id]"
        :src="tile.url"
        alt=""
        loading="lazy"
        referrerpolicy="no-referrer"
        @error="failedTiles[tile.id] = true"
      />
    </span>
  </span>

  <span v-else class="ktv-unit-visual is-mono" :class="sizeClass" aria-hidden="true">
    <span class="av-fallback">{{ getMonogram(unitName) }}</span>
  </span>
</template>
