<script setup lang="ts">
import { computed } from "vue";
import { matchesMultiKeywords, shouldDisplayZh } from "@/domain/search";
import { useCatalogStore } from "@/stores/catalog";
import type { Member, Song } from "@/types";
import AvatarBadge from "./AvatarBadge.vue";

const props = defineProps<{
  query: string;
  open: boolean;
  activeIndex: number;
}>();

const emit = defineEmits<{
  (e: "select-query", q: string): void;
  (e: "select-member", mid: string): void;
  (e: "close"): void;
}>();

const catalog = useCatalogStore();

function extractShortSongTitle(song: Song): string {
  let t = String(song.title || "").trim();
  t = t.replace(/【[^】]*】/g, " ").replace(/\[[^\]]*\]/g, " ");
  t = t.replace(/\((official|cover|original|mv|short ver\.?|full ver\.?|acoustic[^)]*)\)/gi, " ");
  t = t.replace(/\s+/g, " ").trim();
  if (t.includes(" / ")) {
    const parts = t.split(" / ").map((x) => x.trim()).filter(Boolean);
    if (parts.length >= 2) t = parts[0]!;
  } else if (t.includes("／")) {
    const parts = t.split("／").map((x) => x.trim()).filter(Boolean);
    if (parts.length >= 2) t = parts[0]!;
  }
  return t || song.title || "";
}

interface HighlightSegment {
  key: string;
  text: string;
  hit: boolean;
}

/** 纯数据高亮切分（带稳定 key，零 v-html） */
function splitHighlight(text: string, query: string, keyPrefix: string): HighlightSegment[] {
  const tokens = String(query || "")
    .trim()
    .split(/\s+/)
    .filter((t) => t.length > 0)
    .sort((a, b) => b.length - a.length);
  if (tokens.length === 0) {
    return [{ key: `${keyPrefix}:0:0`, text, hit: false }];
  }
  const escaped = tokens.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const re = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(re).filter((p) => p.length > 0);
  const lowerTokens = new Set(tokens.map((t) => t.toLowerCase()));
  let offset = 0;
  return parts.map((p) => {
    const hit = lowerTokens.has(p.toLowerCase());
    const seg: HighlightSegment = {
      key: `${keyPrefix}:${offset}:${hit ? 1 : 0}`,
      text: p,
      hit,
    };
    offset += p.length;
    return seg;
  });
}

export type SuggestOption =
  | {
      key: string;
      kind: "query";
      query: string;
      label: string;
      isRawDirect?: boolean;
      segments: HighlightSegment[];
      tag?: string;
      dividerBefore?: boolean;
    }
  | {
      key: string;
      kind: "song";
      id: string;
      title: string;
      segments: HighlightSegment[];
      sub: string;
      zhTag: string;
      url: string;
      thumb: string;
    }
  | {
      key: string;
      kind: "member";
      member: Member;
      displayName: string;
      segments: HighlightSegment[];
      color: string;
      avatar: string;
    };

const options = computed<SuggestOption[]>(() => {
  const q = props.query.trim();
  if (!props.open || !q || !catalog.loaded) return [];

  const matchedMembers = catalog.indexedMembers
    .filter((m) => matchesMultiKeywords(m._searchKey || "", q))
    .sort((a, b) => b.soloViews - a.soloViews);

  const matchedSongs = catalog.indexedSongs
    .filter((s) => matchesMultiKeywords(s._searchKey || "", q))
    .sort((a, b) => b.views - a.views);

  const directKey = `direct:${q}`;
  const list: SuggestOption[] = [
    {
      key: directKey,
      kind: "query",
      query: q,
      label: `搜索“${q}”`,
      isRawDirect: true,
      segments: [],
    },
  ];

  for (const s of matchedSongs.slice(0, 2)) {
    const title = extractShortSongTitle(s);
    const singers = (s.members || [])
      .slice(0, 3)
      .map((mid) => {
        const m = catalog.membersById.get(mid);
        return m ? m.zhName || m.name : mid;
      })
      .join(" / ");
    const itemKey = `song:${s.id}`;
    list.push({
      key: itemKey,
      kind: "song",
      id: s.id,
      title,
      segments: splitHighlight(title, q, itemKey),
      sub: singers || s.channel || "Hololive",
      zhTag: shouldDisplayZh(s, s._zhTitle) ? s._zhTitle || "" : "",
      url: `https://www.youtube.com/watch?v=${encodeURIComponent(s.id)}`,
      thumb: `https://i.ytimg.com/vi/${encodeURIComponent(s.id)}/default.jpg`,
    });
  }

  if (matchedMembers.length > 0) {
    const m = matchedMembers[0]!;
    const displayName = m.zhName && m.zhName !== m.name ? `${m.zhName} (${m.name})` : m.name;
    const itemKey = `member:${m.id}`;
    list.push({
      key: itemKey,
      kind: "member",
      member: m,
      displayName,
      segments: splitHighlight(displayName, q, itemKey),
      color: catalog.getMemberColor(m.id),
      avatar: catalog.getMemberAvatarUrl(m.id),
    });
  }

  const suggestions: Array<{ text: string; tag: string }> = [];
  const seen = new Set<string>([q.toLowerCase()]);
  const addSuggestion = (text: string, tag = "") => {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean || seen.has(clean.toLowerCase())) return;
    seen.add(clean.toLowerCase());
    suggestions.push({ text: clean, tag });
  };

  if (matchedMembers.length > 0) {
    const primaryM = matchedMembers[0]!;
    const mName = primaryM.zhName || primaryM.name;
    addSuggestion(mName);
    if (primaryM.name && primaryM.name !== mName) addSuggestion(primaryM.name);
    for (const s of matchedSongs) {
      if (suggestions.length >= 5) break;
      const shortTitle = extractShortSongTitle(s);
      if (shortTitle.length <= 24) {
        addSuggestion(
          `${mName} ${shortTitle}`,
          s._zhTitle && shouldDisplayZh(s, s._zhTitle) ? s._zhTitle : ""
        );
      }
    }
  } else {
    for (const s of matchedSongs) {
      if (suggestions.length >= 5) break;
      const shortTitle = extractShortSongTitle(s);
      if (s._zhTitle) addSuggestion(s._zhTitle);
      if (shortTitle.length <= 28) addSuggestion(shortTitle);
    }
  }

  suggestions.slice(0, 5).forEach((item, idx) => {
    const itemKey = `suggest:${item.text.toLowerCase()}`;
    list.push({
      key: itemKey,
      kind: "query",
      query: item.text,
      label: item.text,
      segments: splitHighlight(item.text, q, itemKey),
      tag: item.tag,
      dividerBefore: idx === 0,
    });
  });

  return list;
});

defineExpose({ options });
</script>

<template>
  <div
    id="songSearchDropdown"
    class="search-dropdown"
    :class="{ hidden: options.length === 0 }"
    role="listbox"
    aria-label="搜索推荐"
  >
    <template v-for="(opt, idx) in options" :key="opt.key">
      <div v-if="opt.kind === 'query' && opt.dividerBefore" class="suggest-divider" />

      <button
        v-if="opt.kind === 'query'"
        type="button"
        class="suggest-item"
        :class="{ active: idx === activeIndex }"
        role="option"
        @mousedown.prevent="emit('select-query', opt.query)"
      >
        <span class="suggest-icon" aria-hidden="true">
          <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none">
            <circle cx="7.2" cy="7.2" r="4.8" stroke="currentColor" stroke-width="1.5" />
            <path d="M11 11l3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
          </svg>
        </span>
        <span class="suggest-text">
          <span class="suggest-main">
            <template v-if="opt.isRawDirect">{{ opt.label }}</template>
            <template v-else>
              <template v-for="seg in opt.segments" :key="seg.key">
                <mark v-if="seg.hit" class="suggest-hl">{{ seg.text }}</mark>
                <template v-else>{{ seg.text }}</template>
              </template>
            </template>
          </span>
        </span>
        <span v-if="opt.tag" class="suggest-tag">{{ opt.tag }}</span>
      </button>

      <a
        v-else-if="opt.kind === 'song'"
        class="suggest-item"
        :class="{ active: idx === activeIndex }"
        role="option"
        :href="opt.url"
        target="_blank"
        rel="noopener noreferrer"
        @click="emit('close')"
      >
        <img class="suggest-thumb" :src="opt.thumb" alt="" loading="lazy" />
        <span class="suggest-text">
          <span class="suggest-main">
            <template v-for="seg in opt.segments" :key="seg.key">
              <mark v-if="seg.hit" class="suggest-hl">{{ seg.text }}</mark>
              <template v-else>{{ seg.text }}</template>
            </template>
          </span>
          <span class="suggest-sub">{{ opt.sub }}</span>
        </span>
        <span v-if="opt.zhTag" class="suggest-tag">{{ opt.zhTag }}</span>
      </a>

      <button
        v-else
        type="button"
        class="suggest-item"
        :class="{ active: idx === activeIndex }"
        role="option"
        @mousedown.prevent="emit('select-member', opt.member.id)"
      >
        <AvatarBadge
          :url="opt.avatar"
          :label="opt.member.zhName || opt.member.name"
          :color="opt.color"
          size-class="av-suggest"
        />
        <span class="suggest-text">
          <span class="suggest-main">
            <template v-for="seg in opt.segments" :key="seg.key">
              <mark v-if="seg.hit" class="suggest-hl">{{ seg.text }}</mark>
              <template v-else>{{ seg.text }}</template>
            </template>
          </span>
          <span class="suggest-sub">{{ opt.member.gen }} / 单人 {{ opt.member.soloCount }} 首</span>
        </span>
        <span class="suggest-tag">个人榜</span>
      </button>
    </template>
  </div>
</template>
