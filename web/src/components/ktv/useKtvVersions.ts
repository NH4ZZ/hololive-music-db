import { computed, watch } from "vue";
import { formatDuration, normalizeKtvDate } from "@/domain/format";
import { getBiliSpaceUrl, getKtvVideoUrl, normalizeKtvCoverUrl } from "@/domain/ktv/helpers";
import {
  getKtvLangVersionTag,
  parseKtvVersionLabel,
  parseKtvVocalTags,
  type KtvLangVersionTag,
  type KtvVocalTag,
} from "@/domain/ktv/versionGroup";
import { useCatalogStore } from "@/stores/catalog";
import { useKtvStore, type KtvModalLangFilter } from "@/stores/ktv";
import { useModerationStore } from "@/stores/moderation";
import type { KtvVideo } from "@/types";

export interface KtvVersionItem {
  video: KtvVideo;
  url: string;
  spaceUrl: string;
  cover: string;
  dur: string;
  pubDate: string;
  upName: string;
  isOwner: boolean;
  isTrustedUploader: boolean;
  isPendingReview: boolean;
  langTag: KtvLangVersionTag | null;
  versionLabel: string;
  vocalTags: KtvVocalTag[];
  reportUrl: string;
}

const languageLabels = {
  ALL: "全部",
  plain: "常规",
  en_adapt: "英语填词",
  ja_adapt: "日语填词",
  bilingual: "双语/混合",
} satisfies Record<KtvModalLangFilter, string>;

const languageKeys = Object.keys(languageLabels) as KtvModalLangFilter[];

export function useKtvVersions() {
  const catalog = useCatalogStore();
  const moderation = useModerationStore();
  const ktv = useKtvStore();
  const bundle = computed(() => ktv.activeVersionModalBundle);

  const accentStyle = computed(() => {
    const leadMemberId = bundle.value?.clicked.singerIds?.[0] || "";
    const color = leadMemberId ? catalog.getMemberColor(leadMemberId) : "";
    return color ? { "--ktv-modal-accent": color } : undefined;
  });

  const performerLine = computed(() => {
    if (!bundle.value) return "";
    const clicked = bundle.value.clicked;
    const singerNames = (clicked.singerIds || [])
      .map((id) => catalog.membersById.get(id))
      .filter((m): m is NonNullable<typeof m> => Boolean(m))
      .map((m) => m.zhName || m.name);
    const groupNames = clicked.groupIds || [];
    return [...groupNames, ...singerNames].slice(0, 5).join(" / ");
  });

  const items = computed<KtvVersionItem[]>(() => {
    const current = bundle.value;
    if (!current) return [];
    return current.items.map((v) => {
      const vis = moderation.getVideoVisibility(v);
      return {
        video: v,
        url: getKtvVideoUrl(v),
        spaceUrl: getBiliSpaceUrl(v.uid),
        cover: normalizeKtvCoverUrl(v.cover),
        dur: typeof v.duration === "number" ? formatDuration(v.duration) : v.duration || "",
        pubDate: normalizeKtvDate(v.publishDate),
        upName: v.uploader || `UID ${v.uid}`,
        isOwner: vis.isOwner,
        isTrustedUploader: vis.isTrustedUploader,
        isPendingReview: vis.isPendingReview,
        langTag: getKtvLangVersionTag(v),
        versionLabel: parseKtvVersionLabel(v, current.matchedSongs),
        vocalTags: parseKtvVocalTags(v),
        reportUrl: moderation.buildReportUrl(v),
      };
    });
  });

  const languageOptions = computed(() => {
    const counts = new Map<KtvModalLangFilter, number>();
    for (const item of items.value) {
      const key = item.langTag?.key ?? "plain";
      counts.set(key, (counts.get(key) ?? 0) + 1);
    }
    if (counts.size < 2) return [];
    counts.set("ALL", items.value.length);
    return languageKeys
      .filter((key) => counts.has(key))
      .map((key) => ({ key, label: languageLabels[key], count: counts.get(key) }));
  });

  const visible = computed(() => {
    const filter = ktv.versionModalLangFilter;
    if (filter === "ALL") return items.value;
    return items.value.filter((item) => (item.langTag?.key ?? "plain") === filter);
  });

  // 隐藏或剔除当前语种的最后一个版本后，自动回到全部版本。
  watch(visible, (list) => {
    if (!list.length && items.value.length) ktv.setVersionModalLangFilter("ALL");
  });

  const preview = computed(() =>
    visible.value.find((item) => item.video.bvid === ktv.versionModalPreviewBvid)
      ?? visible.value[0] ?? items.value[0]
  );

  const matchNotice = computed(() => {
    if (!catalog.coverage) return "暂时无法核对字幕版本。";
    const item = preview.value;
    if (!item) return "";
    const matched = ktv.coverageReverseMap.get(item.video.bvid)?.exactSongIds.size;
    if (item.isPendingReview) {
      return matched
        ? "字幕待核验。"
        : "字幕版本待核验。如有误，请点「报错」。";
    }
    return matched ? "" : "曲库里暂时没找到同一版本。";
  });

  return { bundle, accentStyle, performerLine, items, languageOptions, visible, preview, matchNotice };
}
