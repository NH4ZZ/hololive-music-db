import { buildKtvReportUrl } from "@/domain/ktv/helpers";
import type { KtvVideo } from "@/types";

export type SubtitleRequestBackendKind = "github-issue" | "cloudflare" | "supabase";

export type SubtitleRequestKind = "ktv-report" | "subtitle-request";

export interface SubtitleRequestCapabilities {
  /** 提交是否直接写入实时队列（GitHub Issue 跳转为 false，远端后端为 true） */
  realtime: boolean;
  /** 是否需要登录鉴权 */
  requiresAuth: boolean;
  /** 是否支持拉取已有求字幕/纠错队列 */
  supportsListing: boolean;
  /** 是否支持为队列条目投票 */
  supportsVoting: boolean;
  /** 通道可读名称 */
  channelLabel: string;
}

export interface SubtitleRequestDraft {
  kind: SubtitleRequestKind;
  songId?: string;
  songTitle?: string;
  video?: Partial<Pick<KtvVideo, "bvid" | "title" | "uploader" | "url">> | null;
  note?: string;
}

export interface SubtitleRequestRecord {
  id: string;
  kind: SubtitleRequestKind;
  songId?: string;
  bvid?: string;
  note?: string;
  status: "open" | "resolved" | "closed";
  votes?: number;
  createdAt: string;
}

export interface SubtitleRequestSubmitResult {
  mode: "external-url" | "submitted";
  url?: string;
  record?: SubtitleRequestRecord;
}

/**
 * KTV 纠错与求字幕队列仓储抽象：
 * - 当前阶段落地 `GithubIssueSubtitleRequestRepository`（纯静态预填 GitHub Issue 链接，零后端依赖）；
 * - 未来可平滑切换至 Cloudflare Workers + D1 或 Supabase 实时队列与投票系统。
 */
export interface SubtitleRequestRepository {
  readonly backend: SubtitleRequestBackendKind;
  readonly capabilities: SubtitleRequestCapabilities;
  list(): Promise<SubtitleRequestRecord[]>;
  buildExternalUrl(draft: SubtitleRequestDraft): string;
  submit(draft: SubtitleRequestDraft): Promise<SubtitleRequestSubmitResult>;
  vote?(requestId: string): Promise<void>;
}

const GITHUB_NEW_ISSUE_BASE = "https://github.com/NH4ZZ/hololive-music-db/issues/new";

function buildSubtitleRequestIssueUrl(draft: SubtitleRequestDraft): string {
  const songId = String(draft.songId || "").trim();
  const songTitle = String(draft.songTitle || "").trim();
  const note = String(draft.note || "").trim();
  const ytUrl = songId ? `https://www.youtube.com/watch?v=${encodeURIComponent(songId)}` : "";
  const title = `[求字幕] ${songTitle ? songTitle.slice(0, 60) : songId || "未命名曲目"}`;
  const body = [
    "## 求字幕曲目信息",
    `- **曲目名称**：${songTitle || "（未填写）"}`,
    songId ? `- **YouTube ID**：${songId}` : "",
    ytUrl ? `- **原曲链接**：${ytUrl}` : "",
    "",
    "## 补充说明",
    note || "（可选）",
  ]
    .filter((line) => line !== "")
    .join("\n");
  const params = new URLSearchParams({
    labels: "ktv-request",
    title,
    body,
  });
  return `${GITHUB_NEW_ISSUE_BASE}?${params.toString()}`;
}

export class GithubIssueSubtitleRequestRepository implements SubtitleRequestRepository {
  readonly backend: SubtitleRequestBackendKind = "github-issue";
  readonly capabilities: SubtitleRequestCapabilities = {
    realtime: false,
    requiresAuth: false,
    supportsListing: false,
    supportsVoting: false,
    channelLabel: "GitHub Issue",
  };

  async list(): Promise<SubtitleRequestRecord[]> {
    return [];
  }

  buildExternalUrl(draft: SubtitleRequestDraft): string {
    if (draft.kind === "ktv-report") {
      return buildKtvReportUrl(draft.video);
    }
    return buildSubtitleRequestIssueUrl(draft);
  }

  async submit(draft: SubtitleRequestDraft): Promise<SubtitleRequestSubmitResult> {
    return {
      mode: "external-url",
      url: this.buildExternalUrl(draft),
    };
  }
}

export function parseSubtitleRequestBackend(raw?: string | null): SubtitleRequestBackendKind {
  const val = String(raw ?? "")
    .trim()
    .toLowerCase();
  if (val === "cloudflare") return "cloudflare";
  if (val === "supabase") return "supabase";
  return "github-issue";
}

export function createSubtitleRequestRepository(
  backend?: string | null
): SubtitleRequestRepository {
  const kind = parseSubtitleRequestBackend(
    backend ??
      (typeof import.meta !== "undefined" ? import.meta.env?.VITE_SUBTITLE_REQUEST_BACKEND : undefined)
  );
  if (kind === "github-issue") {
    return new GithubIssueSubtitleRequestRepository();
  }
  throw new Error(
    `SubtitleRequestRepository 后端 "${kind}" 仅为扩展预留接口，当前版本仅实现 "github-issue"（静态链接跳转）适配。`
  );
}

export function resolveSubtitleRequestRepository(backend?: string | null): {
  repository: SubtitleRequestRepository;
  warning: string | null;
} {
  try {
    return {
      repository: createSubtitleRequestRepository(backend),
      warning: null,
    };
  } catch (err) {
    return {
      repository: new GithubIssueSubtitleRequestRepository(),
      warning: err instanceof Error ? err.message : String(err),
    };
  }
}
