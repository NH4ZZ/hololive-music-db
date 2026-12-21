<script setup lang="ts">
import { computed } from "vue";
import AvatarBadge from "@/components/common/AvatarBadge.vue";
import { cleanDebut, formatCompactViews } from "@/domain/format";
import { useCatalogStore } from "@/stores/catalog";
import { useMembersStore } from "@/stores/members";
import type { Member } from "@/types";

const props = defineProps<{
  member: Member;
}>();

const catalog = useCatalogStore();
const membersStore = useMembersStore();

const primaryName = computed(() => props.member.zhName || props.member.name);
const secondaryName = computed(() =>
  props.member.zhName && props.member.zhName !== props.member.name ? props.member.name : ""
);
const profile = computed(() => catalog.getMemberProfile(props.member.id));
const memberColor = computed(() => profile.value?.color || "");
</script>

<template>
  <div
    id="memberProfileCard"
    class="member-profile-band"
    :style="memberColor ? { '--member-color': memberColor } : undefined"
  >
    <div class="profile-stage-body">
      <div class="profile-identity">
        <div class="profile-head-row">
          <AvatarBadge
            :url="catalog.getMemberAvatarUrl(member.id)"
            :label="primaryName"
            :color="memberColor"
            size-class="av-profile"
          />
          <div class="profile-titles">
            <div class="profile-name-line">
              <h2>{{ primaryName }}</h2>
              <span v-if="secondaryName" class="profile-en-name">{{ secondaryName }}</span>
              <button
                v-if="profile"
                id="toggleMemberBioBtn"
                class="bio-toggle-btn"
                :class="{ 'is-open': membersStore.memberBioOpen }"
                type="button"
                :aria-expanded="membersStore.memberBioOpen"
                aria-controls="memberBioDrawer"
                title="成员简介"
                @click="membersStore.memberBioOpen = !membersStore.memberBioOpen"
              >
                <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
                  <circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.5" />
                  <path d="M8 7.2v3.6M8 5h.01" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
                </svg>
                <span>简介</span>
              </button>
            </div>
            <div class="profile-meta-chips">
              <span class="profile-tag">{{ member.gen }}</span>
              <span class="profile-tag">{{ member.branch }}</span>
              <span class="profile-date">
                <svg class="ui-ico" viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden="true">
                  <rect x="2.2" y="3.2" width="11.6" height="10.4" rx="1.6" stroke="currentColor" stroke-width="1.4" />
                  <path d="M5.2 1.8v2.6M10.8 1.8v2.6M2.2 6.8h11.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                </svg>
                <span>{{ cleanDebut(member.debut) }}</span>
              </span>
              <span v-if="member.status === 'graduated'" class="badge badge-grad">已毕业</span>
            </div>
          </div>
        </div>

        <div
          v-if="profile"
          id="memberBioDrawer"
          class="collapse-drawer member-bio-drawer"
          :class="{ 'is-open': membersStore.memberBioOpen }"
          :aria-hidden="!membersStore.memberBioOpen"
        >
          <div class="collapse-inner">
            <div class="profile-editorial">
              <p class="profile-greeting">{{ profile.greeting }}</p>
              <p class="profile-style-line">
                <svg class="ui-ico" viewBox="0 0 16 16" width="14" height="14" fill="none" aria-hidden="true">
                  <path d="M6 12.2V3.8l7-1.4v8.2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                  <circle cx="4.3" cy="12.2" r="1.8" stroke="currentColor" stroke-width="1.5" />
                  <circle cx="11.3" cy="10.6" r="1.8" stroke="currentColor" stroke-width="1.5" />
                </svg>
                <span>{{ profile.musicStyle }}</span>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="profile-metrics-rail">
      <div class="profile-metric">
        <strong class="metric-accent">{{ formatCompactViews(member.soloViews) }}</strong>
        <span>单人播放</span>
      </div>
      <div class="profile-metric">
        <strong>{{ member.soloCount }}</strong>
        <span>单人曲</span>
      </div>
      <div class="profile-metric">
        <strong>{{ member.soloOriginalCount }} / {{ member.soloCoverCount }}</strong>
        <span>原创 / 翻唱</span>
      </div>
      <div class="profile-metric">
        <strong>{{ member.collabCount }}</strong>
        <span>合作曲</span>
      </div>
      <div v-if="membersStore.soloAllSongs.length > 0 && catalog.coverage" class="profile-metric">
        <strong>{{ membersStore.soloExactKtvCount }} / {{ membersStore.soloAllSongs.length }}</strong>
        <span>KTV 同版</span>
      </div>
    </div>
  </div>
</template>
