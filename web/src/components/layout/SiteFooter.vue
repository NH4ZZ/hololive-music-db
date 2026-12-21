<script setup lang="ts">
import { computed } from "vue";
import { resolveLegacyFallbackUrl } from "@/data/loaders/loadJson";
import { useCatalogStore } from "@/stores/catalog";

const catalog = useCatalogStore();
const totalSongsText = computed(() =>
  catalog.music?.stats ? `${catalog.music.stats.totalSongs.toLocaleString()} 首` : ""
);
const legacyFallbackUrl = computed(() => {
  if (typeof window === "undefined") return "";
  return resolveLegacyFallbackUrl(window.location.pathname);
});
</script>

<template>
  <footer class="site-footer">
    <div class="container footer-inner">
      <span>Hololive Fan Wiki / YouTube</span>
      <div class="footer-right">
        <span id="footerMeta">{{ totalSongsText }}</span>
        <a
          v-if="legacyFallbackUrl"
          class="footer-legacy-link"
          data-legacy-fallback-link="1"
          :href="legacyFallbackUrl"
          title="若新版界面存在异常，可切换至旧版静态页面应急入口"
        >
          旧版应急入口
        </a>
      </div>
    </div>
  </footer>
</template>

<style scoped>
.footer-right {
  display: inline-flex;
  align-items: center;
  gap: 12px;
}

.footer-legacy-link {
  color: inherit;
  opacity: 0.72;
  text-decoration: none;
  font-size: 0.8rem;
  border-bottom: 1px dashed currentColor;
  transition: opacity 0.16s ease;
}

.footer-legacy-link:hover {
  opacity: 1;
}
</style>
