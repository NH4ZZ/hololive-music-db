import {
  readBvidArrayStorage,
  STORAGE_KEYS,
  writeBvidArrayStorage,
} from "@/composables/useLocalStorageRef";
import { loadJson } from "@/data/loaders/loadJson";
import { KTV_OVERRIDES_EDIT_URL } from "@/domain/ktv/helpers";
import { buildMergedKtvOverridesPayload, normalizeBvidList } from "@/domain/ktv/visibility";
import type { KtvOverrides } from "@/types";

export type ModerationBackendKind = "static" | "cloudflare" | "supabase";

export interface ModerationCapabilities {
  /** 剔除操作是否立即对全站访客生效（静态文件模式为 false，远端后端为 true） */
  realtime: boolean;
  /** 写操作是否需要站长登录鉴权 */
  requiresAuth: boolean;
  /** 是否提供导出合并后 ktv_overrides.json 的能力 */
  canExportFile: boolean;
  /** 当前适配器的可读说明（供站长管理条展示） */
  modeLabel: string;
}

export interface ModerationOverridesResult {
  overrides: KtvOverrides | null;
  loaded: boolean;
  error: string | null;
}

export interface UndoRejectResult {
  removed: string | null;
  remaining: string[];
}

/**
 * 第 2 层人工覆写仓储抽象：
 * - 当前阶段落地 `StaticFileModerationRepository`（读取 `data/ktv_overrides.json` + localStorage 暂存 + 导出 JSON）；
 * - 未来接入 Cloudflare Workers + D1 或 Supabase 时只需新增实现并经 `VITE_MODERATION_BACKEND` 切换，Store 与组件零改动。
 * - 远端模式约定仅存储增量（delta），定时压实回 `data/ktv_overrides.json`，保持 Python 抓取管线只认仓库文件。
 */
export interface ModerationRepository {
  readonly backend: ModerationBackendKind;
  readonly capabilities: ModerationCapabilities;
  loadOverrides(): Promise<ModerationOverridesResult>;
  listPendingRejects(): Promise<string[]>;
  readPendingRejectsSync(): string[];
  reject(bvid: string, note?: string): Promise<string[]>;
  undoReject(bvid?: string): Promise<UndoRejectResult>;
  listPendingApproves?(): Promise<string[]>;
  readPendingApprovesSync?(): string[];
  approve?(bvid: string, note?: string): Promise<string[]>;
  undoApprove?(bvid?: string): Promise<UndoRejectResult>;
  buildExportPayload(
    baseOverrides?: KtvOverrides | null,
    stagedOverride?: readonly string[],
    stagedApprovedOverride?: readonly string[]
  ): Promise<KtvOverrides>;
  buildExportPayloadSync(
    baseOverrides?: KtvOverrides | null,
    stagedOverride?: readonly string[],
    stagedApprovedOverride?: readonly string[]
  ): KtvOverrides;
  getEditOverridesUrl(): string | null;
}

export interface StaticModerationRepositoryOptions {
  overridesPath?: string;
  storageKey?: string;
  approvedStorageKey?: string;
  editUrl?: string;
}

export class StaticFileModerationRepository implements ModerationRepository {
  readonly backend: ModerationBackendKind = "static";
  readonly capabilities: ModerationCapabilities = {
    realtime: false,
    requiresAuth: false,
    canExportFile: true,
    modeLabel: "静态覆写（本地暂存 + 导出 JSON）",
  };

  private readonly overridesPath: string;
  private readonly storageKey: string;
  private readonly approvedStorageKey: string;
  private readonly editUrl: string;
  private cachedOverrides: KtvOverrides | null = null;

  constructor(options: StaticModerationRepositoryOptions = {}) {
    this.overridesPath = options.overridesPath ?? "data/ktv_overrides.json";
    this.storageKey = options.storageKey ?? STORAGE_KEYS.KTV_ADMIN_STAGED;
    this.approvedStorageKey = options.approvedStorageKey ?? STORAGE_KEYS.KTV_ADMIN_STAGED_APPROVED;
    this.editUrl = options.editUrl ?? KTV_OVERRIDES_EDIT_URL;
  }

  async loadOverrides(): Promise<ModerationOverridesResult> {
    const res = await loadJson<KtvOverrides>(this.overridesPath, {
      cache: "no-store",
      optional: true,
    });
    this.cachedOverrides = res.data;
    return {
      overrides: res.data,
      loaded: res.loaded,
      error: res.loaded ? null : (res.error?.message ?? `无法加载 ${this.overridesPath}`),
    };
  }

  readPendingRejectsSync(): string[] {
    return normalizeBvidList(readBvidArrayStorage(this.storageKey));
  }

  async listPendingRejects(): Promise<string[]> {
    return this.readPendingRejectsSync();
  }

  async reject(bvid: string, _note?: string): Promise<string[]> {
    const clean = String(bvid || "").trim();
    const current = this.readPendingRejectsSync();
    if (!clean) return current;
    const currentApproved = this.readPendingApprovesSync();
    if (currentApproved.includes(clean)) {
      writeBvidArrayStorage(
        this.approvedStorageKey,
        currentApproved.filter((id) => id !== clean)
      );
    }
    if (current.includes(clean)) return current;
    const next = [...current, clean];
    writeBvidArrayStorage(this.storageKey, next);
    return next;
  }

  readPendingApprovesSync(): string[] {
    return normalizeBvidList(readBvidArrayStorage(this.approvedStorageKey));
  }

  async listPendingApproves(): Promise<string[]> {
    return this.readPendingApprovesSync();
  }

  async approve(bvid: string, _note?: string): Promise<string[]> {
    const clean = String(bvid || "").trim();
    const current = this.readPendingApprovesSync();
    if (!clean) return current;
    const currentRejected = this.readPendingRejectsSync();
    if (currentRejected.includes(clean)) {
      writeBvidArrayStorage(
        this.storageKey,
        currentRejected.filter((id) => id !== clean)
      );
    }
    if (current.includes(clean)) return current;
    const next = [...current, clean];
    writeBvidArrayStorage(this.approvedStorageKey, next);
    return next;
  }

  async undoApprove(bvid?: string): Promise<UndoRejectResult> {
    const current = this.readPendingApprovesSync();
    if (current.length === 0) {
      return { removed: null, remaining: [] };
    }
    const target = typeof bvid === "string" ? bvid.trim() : "";
    let removed: string | null = null;
    let remaining: string[];

    if (target) {
      const idx = current.lastIndexOf(target);
      if (idx < 0) {
        return { removed: null, remaining: current };
      }
      removed = current[idx] ?? null;
      remaining = [...current.slice(0, idx), ...current.slice(idx + 1)];
    } else {
      removed = current[current.length - 1] ?? null;
      remaining = current.slice(0, -1);
    }

    writeBvidArrayStorage(this.approvedStorageKey, remaining);
    return { removed, remaining };
  }

  async undoReject(bvid?: string): Promise<UndoRejectResult> {
    const current = this.readPendingRejectsSync();
    if (current.length === 0) {
      return { removed: null, remaining: [] };
    }
    const target = typeof bvid === "string" ? bvid.trim() : "";
    let removed: string | null = null;
    let remaining: string[];

    if (target) {
      const idx = current.lastIndexOf(target);
      if (idx < 0) {
        return { removed: null, remaining: current };
      }
      removed = current[idx] ?? null;
      remaining = [...current.slice(0, idx), ...current.slice(idx + 1)];
    } else {
      removed = current[current.length - 1] ?? null;
      remaining = current.slice(0, -1);
    }

    writeBvidArrayStorage(this.storageKey, remaining);
    return { removed, remaining };
  }

  buildExportPayloadSync(
    baseOverrides?: KtvOverrides | null,
    stagedOverride?: readonly string[],
    stagedApprovedOverride?: readonly string[]
  ): KtvOverrides {
    const base = baseOverrides !== undefined ? baseOverrides : this.cachedOverrides;
    const staged = stagedOverride !== undefined ? stagedOverride : this.readPendingRejectsSync();
    const stagedApproved =
      stagedApprovedOverride !== undefined ? stagedApprovedOverride : this.readPendingApprovesSync();
    return buildMergedKtvOverridesPayload(base, staged, stagedApproved);
  }

  async buildExportPayload(
    baseOverrides?: KtvOverrides | null,
    stagedOverride?: readonly string[],
    stagedApprovedOverride?: readonly string[]
  ): Promise<KtvOverrides> {
    return this.buildExportPayloadSync(baseOverrides, stagedOverride, stagedApprovedOverride);
  }

  getEditOverridesUrl(): string | null {
    return this.editUrl;
  }
}

export function parseModerationBackend(raw?: string | null): ModerationBackendKind {
  const val = String(raw ?? "")
    .trim()
    .toLowerCase();
  if (val === "cloudflare") return "cloudflare";
  if (val === "supabase") return "supabase";
  return "static";
}

/**
 * 严格工厂：显式要求未接入的远端后端时抛出清晰错误，便于在配置期与测试期暴露问题。
 */
export function createModerationRepository(
  backend?: string | null,
  options?: StaticModerationRepositoryOptions
): ModerationRepository {
  const kind = parseModerationBackend(
    backend ?? (typeof import.meta !== "undefined" ? import.meta.env?.VITE_MODERATION_BACKEND : undefined)
  );
  if (kind === "static") {
    return new StaticFileModerationRepository(options);
  }
  throw new Error(
    `ModerationRepository 后端 "${kind}" 仅为扩展预留接口，当前版本仅实现 "static"（静态覆写文件）适配。`
  );
}

/**
 * 运行时安全解析：若环境变量配置了尚未接入的远端后端，回退到静态仓储并返回告警，避免页面白屏。
 */
export function resolveModerationRepository(
  backend?: string | null,
  options?: StaticModerationRepositoryOptions
): { repository: ModerationRepository; warning: string | null } {
  try {
    return {
      repository: createModerationRepository(backend, options),
      warning: null,
    };
  } catch (err) {
    return {
      repository: new StaticFileModerationRepository(options),
      warning: err instanceof Error ? err.message : String(err),
    };
  }
}
