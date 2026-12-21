import { ref } from "vue";
import { defineStore } from "pinia";
import type { AppTab } from "@/composables/useHashRoute";
import { readStorage, STORAGE_KEYS, writeStorage } from "@/composables/useLocalStorageRef";
import type { VersionGroupEntry } from "@/domain/ranking/collapse";

export type ViewMode = "list" | "grid";

export type ActivePopover =
  | {
      type: "ktv";
      songId: string;
      anchorRect: { left: number; top: number; bottom: number; width: number; height: number };
    }
  | {
      type: "version";
      songId: string;
      bundle: VersionGroupEntry;
      anchorRect: { left: number; top: number; bottom: number; width: number; height: number };
    };

export const useUiStore = defineStore("ui", () => {
  const activeTab = ref<AppTab>("all");
  const viewMode = ref<ViewMode>(
    readStorage(STORAGE_KEYS.VIEW_MODE, "list") === "grid" ? "grid" : "list"
  );
  // KTV 演唱者参数（P3 先保持与 hash 双向同步，P4 接入完整 KTV 专区）
  const ktvPerformer = ref<string>("ALL");

  const toastMessage = ref<string>("");
  const toastVisible = ref<boolean>(false);
  let toastTimer: ReturnType<typeof setTimeout> | null = null;

  const activePopover = ref<ActivePopover | null>(null);

  function setViewMode(mode: ViewMode): void {
    viewMode.value = mode;
    writeStorage(STORAGE_KEYS.VIEW_MODE, mode);
  }

  function showToast(message: string): void {
    toastMessage.value = message;
    toastVisible.value = true;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastVisible.value = false;
    }, 2400);
  }

  async function copyText(text: string): Promise<boolean> {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch {
      // 浏览器不允许直接写入时，尝试选中文本复制。
    }
    const field = document.createElement("textarea");
    field.value = text;
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    try {
      field.select();
      return document.execCommand("copy");
    } catch {
      return false;
    } finally {
      field.remove();
    }
  }

  function openKtvPopover(songId: string, anchorEl: HTMLElement): void {
    const r = anchorEl.getBoundingClientRect();
    activePopover.value = {
      type: "ktv",
      songId,
      anchorRect: { left: r.left, top: r.top, bottom: r.bottom, width: r.width, height: r.height },
    };
  }

  function openVersionPopover(
    songId: string,
    bundle: VersionGroupEntry,
    anchorEl: HTMLElement
  ): void {
    if (bundle.all.length < 2) return;
    const r = anchorEl.getBoundingClientRect();
    activePopover.value = {
      type: "version",
      songId,
      bundle,
      anchorRect: { left: r.left, top: r.top, bottom: r.bottom, width: r.width, height: r.height },
    };
  }

  function closePopover(): void {
    activePopover.value = null;
  }

  function setPageStageAccent(color: string): void {
    if (typeof document === "undefined") return;
    if (color) {
      document.documentElement.style.setProperty("--stage-accent", color);
      document.documentElement.setAttribute("data-stage-custom", "1");
    } else {
      document.documentElement.style.removeProperty("--stage-accent");
      document.documentElement.removeAttribute("data-stage-custom");
    }
  }

  return {
    activeTab,
    viewMode,
    ktvPerformer,
    toastMessage,
    toastVisible,
    activePopover,
    setViewMode,
    showToast,
    copyText,
    openKtvPopover,
    openVersionPopover,
    closePopover,
    setPageStageAccent,
  };
});
