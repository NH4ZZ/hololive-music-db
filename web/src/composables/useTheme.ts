import { ref } from "vue";
import { readStorage, STORAGE_KEYS, writeStorage } from "./useLocalStorageRef";

export type ThemeMode = "light" | "dark";

const currentTheme = ref<ThemeMode>("light");
let themeInitialized = false;

export function useTheme() {
  const initTheme = (): void => {
    if (themeInitialized || typeof window === "undefined") return;
    themeInitialized = true;
    const saved = readStorage(STORAGE_KEYS.THEME, "");
    const preferDark =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-color-scheme: dark)").matches;
    const theme: ThemeMode = saved === "dark" || saved === "light" ? saved : preferDark ? "dark" : "light";
    currentTheme.value = theme;
    document.documentElement.setAttribute("data-theme", theme);
  };

  const toggleTheme = (e?: MouseEvent): void => {
    if (typeof window === "undefined") return;
    const next: ThemeMode = currentTheme.value === "dark" ? "light" : "dark";
    const applyTheme = () => {
      currentTheme.value = next;
      document.documentElement.setAttribute("data-theme", next);
      writeStorage(STORAGE_KEYS.THEME, next);
    };

    const reduceMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (typeof document.startViewTransition !== "function" || reduceMotion) {
      applyTheme();
      return;
    }

    const target = e?.currentTarget instanceof HTMLElement ? e.currentTarget : null;
    const rect = target?.getBoundingClientRect();
    const x = e?.clientX || (rect ? rect.left + rect.width / 2 : window.innerWidth / 2);
    const y = e?.clientY || (rect ? rect.top + rect.height / 2 : 0);
    const endRadius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y)
    );
    const transition = document.startViewTransition(applyTheme);
    void transition.ready.then(() => {
      document.documentElement.animate(
        {
          clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${endRadius}px at ${x}px ${y}px)`],
        },
        {
          duration: 420,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          pseudoElement: "::view-transition-new(root)",
        }
      );
    });
  };

  return {
    theme: currentTheme,
    initTheme,
    toggleTheme,
  };
}
