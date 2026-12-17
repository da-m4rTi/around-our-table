<script setup lang="ts">
import { ref, computed } from "vue";
import {
  Plus,
  Lock,
  LockOpen,
  Trash2,
  Check,
  UsersRound,
  Sparkles,
  MoveRight,
  RefreshCw,
  MessagesSquare,
} from "lucide-vue-next";
import {
  type Obj,
  data as d,
  planner,
  week,
  send,
  t,
  rows,
  labels,
  days,
  format,
  modal,
  open,
  selected as sel,
  recipes,
  recipe,
  event,
  person,
  problem,
  ask,
  chat,
  member,
  go,
} from "./store";
import { eligible, photo, annual, amount } from "./util";
import Dish from "./Dish.vue";
defineProps<{ dialog?: boolean }>();
const pane = ref("week"),
  wish = ref(""),
  left = ref(d.value.remaining[sel.value.id]?.qty ?? 0);
const s = sel.value;
const m = ref<Obj>({
  day: s.day || days.value.find((v) => v >= d.value.today) || days.value[0],
  slot: s.slot || d.value.slots[0],
  recipe: s.recipe || recipes.value[0]?.id || "",
  kind: s.kind || "cook",
  people: s.people || [],
  portions: s.portions || 1,
  source: s.source || "",
  event: s.event || "",
  cook: s.cook || "",
  note: s.note || "",
  variant: s.variant || null,
});
const guests = computed(() => event(m.value.event)?.guests.length || 0);
function count() {
  m.value.portions = Math.max(
    1,
    amount(
      m.value.people.reduce(
        (sum, id) => sum + person(id).portion,
        guests.value,
      ),
    ),
  );
}
function fill() {
  m.value.people = d.value.people
    .filter((p) => eligible(p, week.value, m.value.day, m.value.slot))
    .map((p) => p.id);
  count();
}
if (!s.id && modal.value === "meal") fill();
const sources = computed(() =>
  [...d.value.previous, ...rows.value].filter(
    (l) => l.kind === "cook" && l.day < m.value.day,
  ),
);
const grouped = (day: string) => rows.value.filter((a) => a.day === day);
const exceptions = (day: string) =>
  d.value.people.filter((p) => !eligible(p, week.value, day, d.value.slots[0]));
const moveDay = ref(s.day || "");
async function move(id: string, day: string) {
  const src = rows.value.find((r) => r.id === id);
  if (!src || src.day === day) return;
  const dest = grouped(day).find((r) => r.slot === src.slot && !r.event);
  await send("move", { id, day, swap: dest?.id }, true);
}
function drop(e: DragEvent, day: string) {
  if (!planner.value) return;
  const rid = e.dataTransfer?.getData("recipe"),
    id = e.dataTransfer?.getData("meal");
  if (rid) open("meal", { day, recipe: rid });
  if (id) move(id, day);
}
const selectedDay = ref(s.day || d.value.key),
  selectedSlot = ref("");
const extras = computed(() => d.value.recipes.filter((r) => r.draft));
const text = (entry: Obj) =>
  recipe(entry.recipe)?.name || labels.value[entry.kind];
</script>
<template>
  <template v-if="!dialog">
    <div class="row">
      <div class="seg">
        <button
          v-for="[id, label] in [
            ['week', t('Week', 'Woche')],
            ['votes', t('Vote', 'Abstimmen')],
            ['wishes', t('Wishes', 'Wünsche')],
          ]"
          :key="id"
          :aria-pressed="pane === id"
          @click="pane = id"
        >
          {{ label }}
        </button>
      </div>
      <div class="inline">
        <button class="icon" aria-label="Chat" @click="chat(d.key)">
          <MessagesSquare />
        </button>
        <button
          v-if="planner"
          class="secondary"
          @click="ask(pane === 'votes' ? 'suggest' : 'plan')"
        >
          <Sparkles />{{ pane === "votes" ? labels.suggest : labels.plan }}
        </button>
      </div>
    </div>
    <div v-if="extras.length" class="notice row">
      {{ extras.length }} {{ t("new recipe drafts", "neue Rezeptentwürfe")
      }}<button class="link" @click="go('recipes')">
        {{ t("Review", "Prüfen") }}
      </button>
    </div>
    <template v-if="pane === 'week'">
      <div v-if="week.draft" class="notice row">
        <div>
          <b>{{ t("Draft", "Entwurf") }}</b> ·
          {{
            t(
              "Your list still uses the published plan.",
              "Die Liste nutzt weiter den bestätigten Plan.",
            )
          }}
        </div>
        <div class="inline" v-if="planner">
          <button class="link" @click="send('discard')">
            {{ t("Discard", "Verwerfen") }}</button
          ><button class="primary" @click="open('review')">
            {{ t("Review plan", "Plan prüfen") }}
          </button>
        </div>
      </div>
      <div class="calendar">
        <article
          v-for="day in days"
          :key="day"
          :class="{ current: day === d.today }"
          @dragover.prevent
          @drop.prevent="drop($event, day)"
        >
          <div class="dayHeading">
            <strong>{{ format(day, { weekday: "short" }) }}</strong
            ><span>{{ format(day) }}</span>
          </div>
          <button class="subtle small" @click="open('attendance', { day })">
            <UsersRound /> {{ d.people.length - exceptions(day).length }} /
            {{ d.people.length }}
          </button>
          <button
            class="tag"
            v-for="e in d.events.filter((e) => annual(day, e.day, e.annual))"
            @click="go('events')"
          >
            {{ e.name }}
          </button>
          <div
            class="entry"
            v-for="entry in grouped(day)"
            :key="entry.id"
            :draggable="planner && !entry.event"
            @dragstart="(e) => e.dataTransfer?.setData('meal', entry.id)"
          >
            <div
              v-if="entry.recipe"
              class="pic"
              :style="photo(recipe(entry.recipe).image)"
            />
            <div class="inner">
              <small>{{ entry.slot }} {{ entry.locked ? "· 🔒" : "" }}</small
              ><button
                class="title"
                @click="
                  planner
                    ? open('meal', entry)
                    : entry.recipe && open('recipe', recipe(entry.recipe))
                "
              >
                {{ text(entry) }}
              </button>
              <div v-if="entry.recipe" class="small">
                {{ entry.kind === "leftovers" ? labels.leftovers + " · " : ""
                }}{{ entry.portions }} ×
                {{ entry.people.map((p) => person(p)?.avatar).join("") }}
              </div>
              <small v-if="entry.cook"
                >{{ t("Cook", "Kocht") }} · {{ person(entry.cook).name }}</small
              ><small v-if="entry.note">{{ entry.note }}</small>
              <p v-if="d.issues[entry.id]" class="alert">
                {{ problem(d.issues[entry.id]) }}
              </p>
              <div class="inline" v-if="planner">
                <button
                  class="icon mini"
                  :aria-label="t('Move', 'Verschieben')"
                  v-if="!entry.event"
                  @click="open('move', entry)"
                >
                  <MoveRight />
                </button>
                <button
                  class="icon mini"
                  :aria-label="t('Lock or unlock', 'Sperre ändern')"
                  @click="send('unlock', { id: entry.id })"
                >
                  <Lock v-if="entry.locked" /><LockOpen v-else />
                </button>
                <button
                  class="icon mini"
                  :aria-label="t('Remove', 'Entfernen')"
                  @click="send('remove', { id: entry.id })"
                >
                  <Trash2 />
                </button>
              </div>
              <button
                class="link small"
                v-if="
                  planner &&
                  entry.kind === 'cook' &&
                  week.meals.some((v) => v.id === entry.id)
                "
                @click="open('left', entry)"
              >
                {{ labels.leftovers }} {{ d.remaining[entry.id]?.qty ?? "" }}
              </button>
            </div>
          </div>
          <button v-if="planner" class="addSlot" @click="open('meal', { day })">
            <Plus />{{ t("Add", "Neu") }}</button
          ><small v-else-if="!grouped(day).length">{{ labels.open }}</small>
        </article>
      </div>
      <div class="row section">
        <h2>{{ t("From your cookbook", "Aus eurem Kochbuch") }}</h2>
        <button class="link" v-if="planner" @click="ask('leftovers')">
          {{ t("Use leftovers", "Reste verwerten") }}
        </button>
      </div>
      <div class="grid"><Dish v-for="r in recipes" :r="r" :key="r.id" /></div>
    </template>
    <template v-if="pane === 'votes'">
      <div class="row section">
        <h2>
          {{
            week.closed
              ? t("Voting closed", "Abstimmung beendet")
              : t("Pick your favorites", "Wählt eure Favoriten")
          }}
        </h2>
        <button v-if="planner" class="secondary" @click="send('close')">
          {{
            week.closed
              ? t("Reopen", "Öffnen")
              : t("Close voting", "Abschließen")
          }}
        </button>
      </div>
      <p>
        {{
          t(
            "Love it +2 · Yes +1 · Neutral 0 · Not for me −1. Tap again to abstain.",
            "Unbedingt +2 · Gerne +1 · Egal 0 · Lieber nicht −1. Erneut antippen zum Enthalten.",
          )
        }}
      </p>
      <div class="grid">
        <div v-for="v in d.ranking" :key="v.recipe">
          <Dish vote :r="recipe(v.recipe)" />
          <div class="row" v-if="planner">
            <button class="link" @click="open('meal', { recipe: v.recipe })">
              {{ t("Plan", "Einplanen") }}</button
            ><button
              class="icon"
              :aria-label="t('Remove', 'Entfernen')"
              @click="send('drop_candidate', { id: v.recipe })"
            >
              <Trash2 />
            </button>
          </div>
        </div>
      </div>
      <template v-if="member && !week.closed"
        ><h3 class="section">{{ t("Add to vote", "Zur Wahl stellen") }}</h3>
        <div class="inline">
          <button
            v-for="r in recipes.filter((x) => !week.board.includes(x.id))"
            class="secondary"
            @click="send('suggest', { id: r.id })"
          >
            <Plus />{{ r.name }}</button
          ><button class="link" @click="go('recipes')">
            {{ t("Open cookbook", "Kochbuch öffnen") }}
          </button>
        </div></template
      >
    </template>
    <template v-if="pane === 'wishes'">
      <div class="row section">
        <h2>{{ t("Family wishes", "Familienwünsche") }}</h2>
        <button class="primary" @click="open('wish')">
          <Plus />{{ t("Add a wish", "Wunsch äußern") }}
        </button>
      </div>
      <div class="card row" v-for="item in d.wishes">
        <label class="inline"
          ><input
            type="checkbox"
            :checked="item.done"
            :disabled="!member"
            @change="send('done_wish', { id: item.id })"
          />{{ item.text }}</label
        ><span>{{ person(item.person).name }}</span>
      </div></template
    >
  </template>
  <template v-else-if="modal === 'meal'">
    <h2>{{ t("Plan a meal", "Essen planen") }}</h2>
    <form @submit.prevent="send('meal', { meal: m, id: s.id || '' }, true)">
      <div class="cols">
        <label
          >{{ t("Day", "Tag")
          }}<select v-model="m.day" @change="fill" :disabled="!!m.event">
            <option v-for="day in days" :value="day">
              {{ format(day, { weekday: "long", day: "numeric" }) }}
            </option>
          </select></label
        >
        <label v-if="m.event"
          >{{ t("Course", "Gang") }}<input v-model="m.slot" required
        /></label>
        <label v-else
          >{{ t("Meal", "Mahlzeit")
          }}<select v-model="m.slot" @change="fill">
            <option v-for="slot in d.slots">{{ slot }}</option>
          </select></label
        >
      </div>
      <label
        >{{ t("Plan", "Eintrag")
        }}<select v-model="m.kind">
          <option
            v-for="kind in [
              'cook',
              'leftovers',
              'away',
              'out',
              'spontaneous',
              'open',
            ]"
            :value="kind"
          >
            {{ labels[kind] }}
          </option>
        </select></label
      >
      <template v-if="['cook', 'leftovers'].includes(m.kind)">
        <label v-if="m.kind === 'cook'"
          >{{ t("Recipe", "Rezept")
          }}<select v-model="m.recipe" required>
            <option v-for="r in recipes" :value="r.id">{{ r.name }}</option>
          </select></label
        >
        <label v-else
          >{{ t("Leftovers from", "Reste von")
          }}<select v-model="m.source" required>
            <option v-for="l in sources" :value="l.id">
              {{ format(l.day) }} · {{ text(l) }} ({{
                d.remaining[l.id]?.qty ?? t("planned", "geplant")
              }})
            </option>
          </select></label
        >
        <b
          >{{ t("Eating together", "Wer isst mit?") }}
          {{ guests ? " + " + guests + " " + t("guests", "Gäste") : "" }}</b
        >
        <div class="inline">
          <label v-for="p in d.people" class="inline"
            ><input
              v-model="m.people"
              :value="p.id"
              type="checkbox"
              @change="count"
            />{{ p.avatar }} {{ p.name }}</label
          >
        </div>
        <div class="cols">
          <label
            >{{ t("Servings incl. leftovers", "Portionen inkl. Reste")
            }}<input
              type="number"
              step="0.1"
              min="0.1"
              max="500"
              v-model="m.portions"
              required /></label
          ><label
            >{{ t("Cooking", "Wer kocht?")
            }}<select v-model="m.cook">
              <option value="">—</option>
              <option v-for="p in d.people" :value="p.id">{{ p.name }}</option>
            </select></label
          >
        </div>
      </template>
      <label
        >{{ t("Note or variant", "Hinweis oder Variante")
        }}<input v-model="m.note"
      /></label>
      <button class="primary">
        <Check />{{ t("Save draft", "Entwurf speichern") }}
      </button>
    </form>
  </template>
  <template v-else-if="modal === 'review'"
    ><h2>{{ t("Review & publish", "Prüfen und bestätigen") }}</h2>
    <div class="line" v-for="row in rows">
      <b>{{ format(row.day) }} · {{ row.slot }}</b> {{ text(row) }}
      <p v-if="d.issues[row.id]" class="alert">
        {{ problem(d.issues[row.id]) }}
      </p>
    </div>
    <h3>{{ t("New shopping list", "Neue Einkaufsliste") }}</h3>
    <div class="line row" v-for="i in d.preview">
      <span>{{ i.name }}</span
      ><span>{{ amount(i.qty) }} {{ i.unit }}</span>
    </div>
    <p class="alert" v-if="Object.keys(d.issues).length">
      {{ problem("blocked") }}
      {{
        Object.values(d.issues)
          .map((code) => problem(String(code)))
          .join(" ")
      }}
    </p>
    <button v-else class="primary wide" @click="send('publish', {}, true)">
      {{ t("Publish plan", "Plan bestätigen") }}
    </button></template
  >
  <template v-else-if="modal === 'wish'"
    ><h2>{{ t("Make a wish", "Wunsch äußern") }}</h2>
    <form @submit.prevent="send('wish', { text: wish }, true)">
      <label
        >{{
          t("What sounds good this week?", "Was wünschst du dir diese Woche?")
        }}<input required maxlength="500" v-model="wish" /></label
      ><button class="primary">{{ t("Save wish", "Wunsch speichern") }}</button>
    </form></template
  >
  <template v-else-if="modal === 'left'"
    ><h2>{{ labels.leftovers }}</h2>
    <form @submit.prevent="send('remaining', { id: s.id, value: left }, true)">
      <label
        >{{ t("Actual servings left", "Übrige Portionen")
        }}<input
          type="number"
          step=".1"
          required
          min="0"
          :max="s.portions"
          v-model="left" /></label
      ><button class="primary">{{ t("Save", "Speichern") }}</button>
    </form></template
  >
  <template v-else-if="modal === 'move'"
    ><h2>{{ t("Move or swap", "Verschieben oder tauschen") }}</h2>
    <select v-model="moveDay">
      <option v-for="day in days" :value="day">
        {{ format(day, { weekday: "long" }) }} ·
        {{ grouped(day).map(text).join(", ") }}
      </option></select
    ><button class="primary wide" @click="move(s.id, moveDay)">
      {{ t("Move or swap", "Verschieben oder tauschen") }}
    </button></template
  >
  <template v-else-if="modal === 'attendance'"
    ><h2>{{ t("Attendance", "Teilnahme") }}</h2>
    <p>{{ format(selectedDay) }}</p>
    <select v-model="selectedSlot">
      <option value="">{{ t("All day", "Ganzer Tag") }}</option>
      <option v-for="slot in d.slots">{{ slot }}</option></select
    ><label class="line inline" v-for="p in d.people"
      ><input
        type="checkbox"
        :disabled="!planner && (!member || p.id !== d.actor)"
        :checked="eligible(p, week, selectedDay, selectedSlot)"
        @change="
          send('attendance', {
            entry: {
              person: p.id,
              day: selectedDay,
              slot: selectedSlot,
              present: ($event.target as HTMLInputElement).checked,
            },
          })
        "
      />{{ p.avatar }} {{ p.name }}</label
    ></template
  >
</template>
