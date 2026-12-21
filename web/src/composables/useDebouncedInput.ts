import { onBeforeUnmount, ref } from "vue";

/**
 * 150ms 防抖 + 中文输入法 IME 兼容控制（对齐 assets/app.js `bindDebouncedSearch` L609–629）。
 */
export function useDebouncedInput(onCommit: (val: string) => void, delay = 150) {
  const isComposing = ref(false);
  let timer: ReturnType<typeof setTimeout> | null = null;

  const schedule = (val: string) => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => onCommit(val), delay);
  };

  const onInput = (e: Event) => {
    if (isComposing.value) return;
    const val = (e.target as HTMLInputElement | null)?.value ?? "";
    schedule(val);
  };

  const onCompositionStart = () => {
    isComposing.value = true;
  };

  const onCompositionEnd = (e: Event) => {
    isComposing.value = false;
    const val = (e.target as HTMLInputElement | null)?.value ?? "";
    schedule(val);
  };

  const cancel = () => {
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
  };

  onBeforeUnmount(cancel);

  return {
    onInput,
    onCompositionStart,
    onCompositionEnd,
    cancel,
  };
}
