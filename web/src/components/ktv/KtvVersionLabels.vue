<script setup lang="ts">
import type { KtvVersionItem } from "./useKtvVersions";

defineProps<{ item: KtvVersionItem; preview?: boolean }>();
</script>

<template>
  <div :class="preview ? 'ktv-preview-badges' : 'ktv-modal-field-row'">
    <span v-if="item.langTag" class="ktv-lang-tag" :class="item.langTag.cls">
      {{ item.langTag.label }}
    </span>
    <span v-if="preview" class="ktv-preview-ver">{{ item.versionLabel }}</span>
    <template v-else>
      <span class="ktv-modal-ver"><strong>{{ item.versionLabel }}</strong></span>
      <div class="ktv-modal-vocals">
        <span v-for="tag in item.vocalTags" :key="tag.cls" class="ktv-vocal-tag" :class="tag.cls">
          {{ tag.label }}
        </span>
      </div>
    </template>
  </div>
</template>
