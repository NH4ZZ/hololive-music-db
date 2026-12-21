<script setup lang="ts">
import { useUiStore } from "@/stores/ui";

const ui = useUiStore();
</script>

<template>
  <div
    id="ktvActionToast"
    class="ktv-toast"
    :class="ui.toastVisible ? 'is-show' : 'hidden'"
    role="status"
    aria-live="polite"
  >
    {{ ui.toastMessage }}
  </div>
</template>
