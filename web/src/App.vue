<script setup lang="ts">
import { computed, onMounted } from "vue";
import { resolveLegacyHomeUrl } from "@/data/loaders/loadJson";
import { useCatalogStore } from "@/stores/catalog";

const catalog = useCatalogStore();

onMounted(() => {
  void catalog.init();
});

const legacyHomeUrl = computed(() =>
  typeof window !== "undefined" ? resolveLegacyHomeUrl(window.location.pathname) : "./"
);

const stats = computed(() => catalog.music?.stats ?? null);
const akatsukiStats = computed(() => catalog.music?.akatsuki?.stats ?? null);
const avatarCount = computed(() => Object.keys(catalog.avatars.members ?? {}).length);
const profileCount = computed(() => Object.keys(catalog.memberProfiles).length);
const zhIdCount = computed(() => Object.keys(catalog.songTranslations.byId ?? {}).length);
const trustedCount = computed(() => catalog.overrides?.trusted_uploaders?.length ?? 0);
</script>

<template>
  <div class="p1-shell">
    <header class="site-header">
      <div class="container header-top">
        <span class="brand">
          <span class="brand-wordmark">
            <span class="brand-en">hololive</span>
            <span class="brand-zh">音乐库 · Vue 3 双轨预览</span>
          </span>
        </span>
        <div class="header-actions">
          <a class="control-btn" :href="legacyHomeUrl">返回当前稳定版</a>
        </div>
      </div>
    </header>

    <main class="container stage-main p1-main">
      <section class="p1-card">
        <h1 class="p1-title">P1 脚手架与运行时数据桥接验证</h1>
        <p class="p1-desc">
          当前处于 Vue 3 + TypeScript + Vite 重构迁移期（<code>/next/</code> 双轨预览），
          所有静态数据均在运行时直接读取既有管线产物，未打入前端 bundle。
        </p>

        <div v-if="catalog.warnings.length > 0" class="p1-warnings" role="status">
          <strong>数据加载提示（{{ catalog.warnings.length }}）</strong>
          <ul>
            <li v-for="(msg, idx) in catalog.warnings" :key="idx">{{ msg }}</li>
          </ul>
        </div>

        <div v-if="catalog.loading" class="p1-status" data-status="loading">
          正在加载静态数据…
        </div>

        <div v-else-if="catalog.error" class="p1-status p1-error" data-status="error">
          数据加载失败：{{ catalog.error }}
        </div>

        <div v-else-if="catalog.loaded && stats" class="p1-grid" data-status="ready">
          <div class="p1-metric">
            <span class="p1-label">总榜曲目</span>
            <strong data-metric="totalSongs">{{ stats.totalSongs }}</strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">原创 / 翻唱 / 合作</span>
            <strong>
              <span data-metric="originalSongs">{{ stats.originalSongs }}</span> /
              <span data-metric="coverSongs">{{ stats.coverSongs }}</span> /
              <span data-metric="collabSongs">{{ stats.collabSongs }}</span>
            </strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">成员数</span>
            <strong data-metric="memberCount">{{ stats.memberCount }}</strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">总播放量</span>
            <strong data-metric="totalViews">{{ stats.totalViews }}</strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">KTV 原始 / 已发布 / 待审 / 拒绝</span>
            <strong>
              <span data-metric="ktvTotal">{{ catalog.ktvAuditCounts.total }}</span> /
              <span data-metric="ktvPublished">{{ catalog.ktvAuditCounts.published }}</span> /
              <span data-metric="ktvPending">{{ catalog.ktvAuditCounts.pending }}</span> /
              <span data-metric="ktvRejected">{{ catalog.ktvAuditCounts.rejected }}</span>
            </strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">KTV 覆盖（同版 / 他版 / 未做）</span>
            <strong v-if="catalog.coverageAllTier">
              <span data-metric="covExact">{{ catalog.coverageAllTier.exact }}</span> /
              <span data-metric="covOther">{{ catalog.coverageAllTier.other }}</span> /
              <span data-metric="covMissing">{{ catalog.coverageAllTier.missing }}</span>
            </strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">晓组织曲目</span>
            <strong data-metric="akatsukiSongs">{{ akatsukiStats?.totalSongs ?? 0 }}</strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">人工覆写层（ktv_overrides.json）</span>
            <strong data-metric="overridesLoaded">
              {{ catalog.overridesLoaded ? `已加载（信任 UP ${trustedCount}）` : "未加载" }}
            </strong>
          </div>
          <div class="p1-metric">
            <span class="p1-label">字典挂载（头像 / 档案 / 译名）</span>
            <strong>
              <span data-metric="avatarMembers">{{ avatarCount }}</span> /
              <span data-metric="memberProfiles">{{ profileCount }}</span> /
              <span data-metric="zhById">{{ zhIdCount }}</span>
            </strong>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>

<style scoped>
.p1-main {
  padding-top: 24px;
  padding-bottom: 48px;
}

.p1-card {
  background: var(--surface, #fff);
  border: 1px solid var(--border, #e5e7eb);
  border-radius: 14px;
  padding: 24px;
}

.p1-title {
  margin: 0 0 8px;
  font-size: 1.25rem;
}

.p1-desc {
  margin: 0 0 20px;
  color: var(--text-muted, #64748b);
  font-size: 0.92rem;
}

.p1-status {
  padding: 16px;
  border-radius: 10px;
  background: var(--surface-2, #f8fafc);
}

.p1-error {
  color: #dc2626;
}

.p1-warnings {
  margin-bottom: 16px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid #f59e0b;
  background: rgba(245, 158, 11, 0.08);
  font-size: 0.86rem;
}

.p1-warnings ul {
  margin: 6px 0 0;
  padding-left: 18px;
}

.p1-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}

.p1-metric {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--border, #e5e7eb);
  background: var(--surface-2, #f8fafc);
}

.p1-label {
  font-size: 0.8rem;
  color: var(--text-muted, #64748b);
}
</style>
