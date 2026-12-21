<script setup lang="ts">
import { useMembersStore } from "@/stores/members";
import MemberDetail from "./MemberDetail.vue";
import MemberDirectory from "./MemberDirectory.vue";

const membersStore = useMembersStore();
</script>

<template>
  <section id="membersView" class="stage-view">
    <MemberDetail v-if="membersStore.selectedMember" />
    <MemberDirectory v-else />
  </section>
</template>
