import { nextTick, type Ref } from "vue";

/**
 * 空间连续滑动指示条定位（对齐 assets/app.js `syncSlidingIndicator` L305–320）。
 */
export function syncSlidingIndicator(
  navEl: HTMLElement | null,
  indicatorEl: HTMLElement | null,
  activeSelector: string,
  instant = false
): void {
  if (!navEl || !indicatorEl) return;
  const activeBtn = navEl.querySelector<HTMLElement>(activeSelector);
  if (!activeBtn) return;

  const inset = 6;
  const left = activeBtn.offsetLeft + inset;
  const width = Math.max(12, activeBtn.offsetWidth - inset * 2);
  if (instant) {
    indicatorEl.style.transition = "none";
  }
  indicatorEl.style.width = `${width}px`;
  indicatorEl.style.transform = `translateX(${left}px)`;
  indicatorEl.style.opacity = "1";
  if (instant) {
    void indicatorEl.offsetWidth;
    indicatorEl.style.transition = "";
  }
}

export function useSlidingIndicator(
  navRef: Ref<HTMLElement | null>,
  indicatorRef: Ref<HTMLElement | null>,
  activeSelector = ".active"
) {
  const sync = (instant = false): void => {
    void nextTick(() => {
      requestAnimationFrame(() => {
        syncSlidingIndicator(navRef.value, indicatorRef.value, activeSelector, instant);
      });
    });
  };
  return { sync };
}
