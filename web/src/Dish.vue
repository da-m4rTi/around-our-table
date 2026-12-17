<script setup lang="ts">
import { Clock, Heart, Utensils, Plus } from "lucide-vue-next";
import { data as d, open, t, week, planner, send } from "./store";
import { photo } from "./util";
import { computed } from "vue";
const props = defineProps<{ r: any; vote?: boolean; occasion?: string }>();
const ballot = computed(() =>
  props.occasion ? week.value.ballots[props.occasion] : week.value,
);
const total = computed(() =>
  Object.values<number>(ballot.value.votes[props.r.id] || {}).reduce(
    (a, b) => a + b,
    0,
  ),
);
const scores = [2, 1, 0, -1];
</script>
<template>
  <article
    class="dish"
    :draggable="planner"
    @dragstart="(e) => e.dataTransfer?.setData('recipe', r.id)"
  >
    <div class="pic" :style="photo(r.image)" @click="open('recipe', r)">
      <Utensils v-if="!r.image" /><button
        class="icon favorite"
        :aria-label="t('Favorite', 'Favorit')"
        :aria-pressed="r.favorites.includes(d.actor)"
        @click.stop="send('favorite', { id: r.id })"
      >
        <Heart
          :fill="r.favorites.includes(d.actor) ? 'currentColor' : 'none'"
        />
      </button>
    </div>
    <div class="dishText">
      <div class="row">
        <button class="title" @click="open('recipe', r)">
          {{ r.name }}</button><button
          v-if="planner && !vote && !r.draft"
          class="icon"
          :aria-label="t('Plan dish', 'Einplanen')"
          @click="open('meal', { recipe: r.id })"
        >
          <Plus />
        </button>
      </div>
      <div class="row small">
        <span><Clock /> {{ r.minutes }} min</span
        ><span v-if="vote">{{ total }} {{ t("pts", "Pkt.") }}</span
        ><span v-else-if="r.draft">{{ t("Draft", "Entwurf") }}</span>
      </div>
      <div class="votes" v-if="vote">
        <button
          v-for="(n, i) in scores"
          :key="n"
          :aria-label="
            [
              t('Love it', 'Unbedingt'),
              t('Yes', 'Gerne'),
              t('Neutral', 'Egal'),
              t('Not for me', 'Lieber nicht'),
            ][i]
          "
          :aria-pressed="ballot.votes[r.id]?.[d.actor] === n"
          :disabled="ballot.closed"
          @click="
            send('vote', {
              id: r.id,
              occasion: props.occasion,
              value: ballot.votes[r.id]?.[d.actor] === n ? null : n,
            })
          "
        >
          {{ ["😍", "👍", "😐", "👎"][i] }}
        </button>
      </div>
    </div>
  </article>
</template>
