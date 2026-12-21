<script setup lang="ts">
import { computed } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";

const catalog = useCatalogStore();
const membersStore = useMembersStore();

const partnerChips = computed(() =>
  membersStore.topCollabPartners.map(({ memberId, count }) => {
    const pm = catalog.membersById.get(memberId);
    const name = pm ? pm.zhName || pm.name : memberId;
    return {
      id: memberId,
      name,
      count,
      avatar: catalog.getMemberAvatarUrl(memberId),
      color: catalog.getMemberColor(memberId) || "var(--accent)",
    };
  })
);
</script>

<template>
  <div v-if="partnerChips.length > 0" id="vbPartnerBar" class="vb-partner-bar">
    <span class="vb-partner-label">常驻搭档</span>
    <div class="vb-partner-chips">
      <button
        v-for="chip in partnerChips"
        :key="chip.id"
        type="button"
        class="vb-partner-chip"
        :class="{ active: membersStore.activePartnerId === chip.id }"
        :data-vb-partner="chip.id"
        :style="{ '--p-color': chip.color }"
        :aria-pressed="membersStore.activePartnerId === chip.id"
        @click="membersStore.toggleCollabPartner(chip.id)"
      >
        <AvatarBadge
          :url="chip.avatar"
          :label="chip.name"
          :color="chip.color"
          size-class="av-pill"
        />
        <span>{{ chip.name }}</span>
        <span class="vb-partner-cnt">{{ chip.count }}</span>
      </button>
    </div>
  </div>
</template>
