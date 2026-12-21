<script setup lang="ts">
import { computed, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    url?: string;
    label: string;
    color?: string;
    sizeClass?: string;
  }>(),
  {
    url: "",
    color: "",
    sizeClass: "",
  }
);

const imgFailed = ref(false);

watch(
  () => props.url,
  () => {
    imgFailed.value = false;
  }
);

const monogram = computed(() => {
  const s = String(props.label || "").trim();
  if (!s) return "H";
  return (Array.from(s)[0] ?? "H").toUpperCase();
});

const frameStyle = computed(() => (props.color ? { "--av-color": props.color } : undefined));
</script>

<template>
  <span class="av-frame" :class="sizeClass" :style="frameStyle" aria-hidden="true">
    <span class="av-fallback">{{ monogram }}</span>
    <img
      v-if="url && !imgFailed"
      :src="url"
      alt=""
      loading="lazy"
      referrerpolicy="no-referrer"
      @error="imgFailed = true"
    />
  </span>
</template>
