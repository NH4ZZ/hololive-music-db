<script setup lang="ts">
import { computed } from "vue";
import { useCatalogStore } from "@/stores/catalog";

const catalog = useCatalogStore();
const totalSongsText = computed(() =>
  catalog.music?.stats ? `${catalog.music.stats.totalSongs.toLocaleString()} 首` : ""
);
</script>

<template>
  <footer class="site-footer">
    <div class="container footer-inner">
      <span>Hololive Fan Wiki / YouTube</span>
      <span id="footerMeta">{{ totalSongsText }}</span>
    </div>
  </footer>
</template>
