<script setup lang="ts">
import { computed, onMounted } from "vue";
import {
  ArrowRight,
  ArrowUpRight,
  Clock,
  UsersRound,
  ChefHat,
  Plus,
  ChevronRight,
  ShoppingBasket,
  CalendarDays,
  Utensils,
  MessageCircle,
} from "lucide-vue-next";
import {
  data as d,
  t,
  actor,
  week,
  format,
  recipe,
  planner,
  open,
  go,
  ask,
  load,
  labels,
  chat,
  recipes,
} from "./store";
import { photo, monday } from "./util";
import Dish from "./Dish.vue";
onMounted(() => {
  if (monday(d.value.today) !== d.value.key) load();
});
const today = computed(() =>
  week.value.meals.filter((m) => m.day === d.value.today),
);
const main = computed(() => today.value.find((m) => m.recipe));
const featured = computed(() =>
  main.value ? recipe(main.value.recipe) : recipes.value[0],
);
const upcoming = computed(() =>
  week.value.meals
    .filter((m) => m !== main.value && m.day >= d.value.today)
    .sort((a, b) => a.day.localeCompare(b.day)),
);
const remaining = computed(() => d.value.list.filter((i) => !i.done).length);
</script>
<template>
  <div class="row heading">
    <div>
      <div class="kicker">
        {{
          format(d.today, { weekday: "long", day: "numeric", month: "long" })
        }}
      </div>
      <h1>
        {{ t("Hello", "Hallo") }}, {{ actor.name }}<span class="dot">.</span>
      </h1>
    </div>
    <button class="primary" @click="open('wish')">
      <Plus />{{ t("Add a wish", "Wunsch äußern") }}
    </button>
  </div>
  <div v-if="today.length && !main" class="notice">
    {{ today.map((item) => item.slot + " · " + labels[item.kind]).join(" / ") }}
  </div>
  <section class="homegrid">
    <article class="hero" v-if="featured">
      <div class="heroPic" :style="photo(featured.image)">
        <Utensils v-if="!featured.image" /><span class="tag">{{
          main ? main.slot : t("Recipe inspiration", "Rezeptidee")
        }}</span>
      </div>
      <div class="heroBody">
        <div class="kicker">
          {{
            main
              ? labels[main.kind]
              : t("From the cookbook", "Aus dem Kochbuch")
          }}
        </div>
        <h2>{{ featured.name }}</h2>
        <p class="inline small">
          <Clock /> {{ featured.minutes }} min <UsersRound />
          {{ main?.portions || featured.serves }}
          {{ t("servings", "Portionen") }}
        </p>
        <p
          class="alert"
          v-if="main && week.meals.some((m) => d.publishedIssues[m.id])"
        >
          {{
            t(
              "Review the plan before cooking.",
              "Bitte den Plan vor dem Kochen prüfen.",
            )
          }}
        </p>
        <button
          class="primary"
          @click="open(main ? 'cook' : 'recipe', featured)"
        >
          <ChefHat />{{
            main
              ? t("Start cooking", "Kochen starten")
              : t("View recipe", "Rezept ansehen")
          }}
        </button>
        <button
          v-if="main && main.kind === 'cook' && planner"
          class="link"
          @click="open('left', main)"
        >
          {{ t("Record leftovers", "Reste erfassen") }} <ArrowRight />
        </button>
      </div>
    </article>
    <article class="hero empty" v-else>
      <div class="heroPic" :style="photo('pasta')" />
      <div class="heroBody">
        <h2>{{ t("Your first family recipe", "Euer erstes Rezept") }}</h2>
        <button class="primary" @click="go('recipes')">
          {{ t("Open cookbook", "Kochbuch öffnen") }} <ArrowRight />
        </button>
      </div>
    </article>
    <aside class="card side">
      <div class="row">
        <h3>{{ t("This week", "Diese Woche") }}</h3>
        <button
          class="icon"
          :aria-label="t('Open plan', 'Zum Plan')"
          @click="go('plan')"
        >
          <ArrowUpRight />
        </button>
      </div>
      <button
        v-for="m in upcoming.slice(0, 3)"
        :key="m.id"
        class="row sideItem"
        @click="go('plan')"
      >
        <span class="thumb" :style="photo(recipe(m.recipe)?.image)" /><span
          ><small>{{ format(m.day, { weekday: "long" }) }}</small
          ><b>{{ recipe(m.recipe)?.name || labels[m.kind] }}</b></span
        ><ChevronRight />
      </button>
      <button
        class="row sideItem"
        @click="go('plan')"
        v-if="!upcoming.length || week.draft"
      >
        <CalendarDays /><span
          ><b>{{
            week.draft
              ? t("Review the draft", "Entwurf prüfen")
              : t("Plan a meal", "Essen planen")
          }}</b
          ><small>{{
            t("Open days are welcome", "Auch einzelne Tage reichen")
          }}</small></span
        ><ChevronRight />
      </button>
      <button class="row sideItem" @click="go('shopping')">
        <ShoppingBasket /><span
          ><b>{{ t("Shopping list", "Einkaufsliste") }}</b
          ><small
            >{{ remaining }} {{ t("items left", "offene Einträge") }}</small
          ></span
        ><ChevronRight />
      </button>
      <button v-if="!upcoming.length" class="row sideItem" @click="chat()">
        <MessageCircle /><span
          ><b>{{ t("Family chat", "Familienchat") }}</b
          ><small>{{
            t("Share ideas and questions", "Ideen und Rückfragen")
          }}</small></span
        ><ChevronRight />
      </button>
    </aside>
  </section>
  <div
    class="row notice"
    v-if="
      d.messages.some(
        (m) => m.question && !d.messages.some((reply) => reply.reply === m.id),
      )
    "
  >
    {{
      t(
        "An agent has a question for the family",
        "Ein Agent hat eine Rückfrage",
      )
    }}<button
      class="link"
      @click="
        chat(
          d.messages.find(
            (m) => m.question && !d.messages.some((r) => r.reply === m.id),
          )?.topic,
        )
      "
    >
      {{ t("Answer", "Antworten") }} <ArrowRight />
    </button>
  </div>
  <div class="row section">
    <h2>
      {{
        week.board.length
          ? t("Family vote", "Familienabstimmung")
          : t("What sounds good?", "Worauf habt ihr Lust?")
      }}
    </h2>
    <button class="link" @click="go(week.board.length ? 'plan' : 'recipes')">
      {{ t("View all", "Alle ansehen") }} <ArrowRight />
    </button>
  </div>
  <p v-if="week.closed && week.board.length">
    {{ t("Voting is closed", "Abstimmung geschlossen") }}
  </p>
  <div class="grid">
    <Dish
      v-for="r in (week.board.length
        ? week.board.map(recipe)
        : recipes.filter((r) => r.id !== featured?.id)
      ).slice(0, 4)"
      :key="r.id"
      :r="r"
      :vote="!!week.board.length"
    />
  </div>
  <button
    class="secondary section"
    v-if="planner && !week.board.length"
    @click="ask('suggest')"
  >
    {{ t("Ask for suggestions", "Vorschläge anfordern") }}
  </button>
</template>
