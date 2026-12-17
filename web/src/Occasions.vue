<script setup lang="ts">
import { ref, computed } from "vue";
import { Plus, Trash2, MessagesSquare, Sparkles } from "lucide-vue-next";
import {
  type Obj,
  data as d,
  planner,
  days,
  send,
  t,
  rows,
  labels,
  open,
  selected as sel,
  recipe,
  format,
  ask,
  chat,
  go,
} from "./store";
import { annual, tags } from "./util";
import { recipes, week, member } from "./store";
import Dish from "./Dish.vue";
const choices = ref<Obj>({});
const vote = (id: string) =>
  week.value.ballots?.[id] || { board: [], votes: {}, closed: false };
defineProps<{ dialog?: boolean }>();
const s = sel.value;
const form = ref<Obj>({
  name: s.name || "",
  day: s.day || d.value.key,
  annual: s.annual || false,
  guests: (s.guests || []).map((g) => ({
    ...g,
    allergies: g.allergies.join(", "),
    avoid: g.avoid.join(", "),
  })),
  notes: s.notes || "",
  tasks: s.tasks || [],
});
const date = (e: Obj) => days.value.find((day) => annual(day, e.day, e.annual));
function save() {
  const info = {
    ...form.value,
    guests: form.value.guests.map((g) => ({
      ...g,
      allergies: tags(g.allergies),
      avoid: tags(g.avoid),
    })),
  };
  send("event", { event: info, id: s.id || "" }, true);
}
</script>
<template>
  <template v-if="!dialog">
    <button v-if="planner" class="primary" @click="open('event')">
      <Plus />{{ t("New occasion", "Neues Fest") }}
    </button>
    <p>
      {{
        t(
          "Select the week of the event to plan its menu.",
          "Wähle die Woche des Festes, um das Menü zu planen.",
        )
      }}
    </p>
    <section class="card section" v-for="e in d.events" :key="e.id">
      <div class="row">
        <div>
          <span class="kicker"
            >{{ date(e) || e.day }} {{ e.annual ? "↻" : "" }}</span
          >
          <h2>{{ e.name }}</h2>
        </div>
        <div class="inline">
          <button class="secondary" v-if="planner" @click="open('event', e)">
            {{ t("Edit", "Bearbeiten") }}</button><button
            class="icon"
            aria-label="Chat"
            @click="chat('event/' + e.id)"
          >
            <MessagesSquare />
          </button>
        </div>
      </div>
      <p>{{ e.notes }}</p>
      <b>{{ e.guests.length }} {{ t("guests", "Gäste") }}</b> ·
      {{ e.guests.map((g) => g.name).join(", ") }}
      <div v-if="date(e)" class="section">
        <h3>{{ t("Menu", "Menü") }}</h3>
        <button
          v-for="m in rows.filter((m) => m.event === e.id)"
          class="line link wide"
          @click="planner ? open('meal', m) : go('plan')"
        >
          {{ m.slot }} · {{ recipe(m.recipe)?.name || labels[m.kind] }} ·
          {{ m.portions }}×
        </button>
        <div class="inline" v-if="planner">
          <button
            class="secondary"
            @click="
              open('meal', {
                event: e.id,
                day: date(e),
                slot: t('Main course', 'Hauptgang'),
              })
            "
          >
            <Plus />{{ t("Course", "Gang") }}</button
          ><button class="secondary" @click="ask('menu', '', 'event/' + e.id)">
            <Sparkles />{{ labels.menu }}</button
          ><button class="link" @click="go('plan')">
            {{ t("Review weekly draft", "Wochenentwurf prüfen") }}
          </button>
        </div>
      </div>
      <template v-if="date(e)">
        <div class="row section">
          <h3>{{ t("Menu vote", "Menüabstimmung") }}</h3>
          <button
            v-if="planner"
            class="link"
            @click="send('close', { occasion: e.id })"
          >
            {{
              vote(e.id).closed
                ? t("Reopen", "Öffnen")
                : t("Close voting", "Abschließen")
            }}
          </button>
        </div>
        <div class="inline" v-if="member && !vote(e.id).closed">
          <select
            :aria-label="t('Menu option', 'Menüvorschlag')"
            v-model="choices[e.id]"
          >
            <option
              v-for="r in recipes.filter(
                (r) => !vote(e.id).board.includes(r.id),
              )"
              :value="r.id"
            >
              {{ r.name }}
            </option>
          </select>
          <button
            class="secondary"
            :disabled="
              !choices[e.id] || vote(e.id).board.includes(choices[e.id])
            "
            @click="send('suggest', { occasion: e.id, id: choices[e.id] })"
          >
            {{ t("Add to vote", "Zur Wahl stellen") }}
          </button>
        </div>
        <div class="grid section" v-if="vote(e.id).board.length">
          <div v-for="rid in vote(e.id).board" :key="rid">
            <Dish :r="recipe(rid)" :occasion="e.id" vote />
            <div v-if="planner" class="row">
              <button
                class="link"
                @click="
                  open('meal', {
                    event: e.id,
                    day: date(e),
                    slot: t('Main course', 'Hauptgang'),
                    recipe: rid,
                  })
                "
              >
                {{ t("Plan course", "Gang einplanen") }}
              </button>
              <button
                class="icon"
                aria-label="Remove"
                @click="send('drop_candidate', { occasion: e.id, id: rid })"
              >
                <Trash2 />
              </button>
            </div>
          </div>
        </div>
      </template>
      <h3 class="section">{{ t("Preparation", "Vorbereitung") }}</h3>
      <label class="line inline" v-for="(task, i) in e.tasks"
        ><input
          type="checkbox"
          :checked="task.done"
          :disabled="!planner"
          @change="send('task_check', { id: e.id, index: i })"
        /><span
          >{{ task.name
          }}<small
            >{{ task.when.replace("T", " ") }} · {{ task.owner }}</small
          ></span
        ></label
      >
    </section>
  </template>
  <template v-else>
    <h2>{{ t("Occasion", "Fest") }}</h2>
    <form @submit.prevent="save">
      <label
        >{{ t("Title", "Titel") }}<input required v-model="form.name"
      /></label>
      <div class="cols">
        <label
          >{{ t("Date", "Datum")
          }}<input type="date" v-model="form.day" required /></label
        ><label class="inline"
          ><input type="checkbox" v-model="form.annual" />{{
            t("Yearly", "Jährlich")
          }}</label
        >
      </div>
      <label
        >{{ t("Notes", "Notizen") }}<textarea v-model="form.notes" />
      </label>
      <div v-for="(g, i) in form.guests" class="group">
        <div class="inline">
          <input
            required
            :placeholder="t('Name', 'Name')"
            v-model="g.name"
          /><select v-model="g.diet">
            <option v-for="k in ['any', 'vegetarian', 'vegan']" :value="k">
              {{ labels[k] }}
            </option></select
          ><button
            type="button"
            aria-label="Remove"
            class="icon"
            @click="form.guests.splice(i, 1)"
          >
            <Trash2 />
          </button>
        </div>
        <label
          >{{ t("Allergies", "Allergien")
          }}<input v-model="g.allergies" /></label
        ><label
          >{{ t("Exclusions", "Ausschlüsse") }}<input v-model="g.avoid"
        /></label>
      </div>
      <button
        class="secondary"
        type="button"
        @click="
          form.guests.push({ name: '', diet: 'any', allergies: '', avoid: '' })
        "
      >
        <Plus />{{ t("Guest", "Gast") }}
      </button>
      <div v-for="(task, i) in form.tasks" class="group">
        <label
          >{{ t("Task", "Aufgabe")
          }}<input v-model="task.name" required /></label
        ><input type="datetime-local" v-model="task.when" required />
        <div class="inline">
          <input :placeholder="t('Who?', 'Wer?')" v-model="task.owner" /><button
            type="button"
            class="icon"
            aria-label="Remove"
            @click="form.tasks.splice(i, 1)"
          >
            <Trash2 />
          </button>
        </div>
      </div>
      <button
        type="button"
        class="secondary"
        @click="
          form.tasks.push({
            name: '',
            owner: '',
            done: false,
            when: form.day + 'T12:00',
          })
        "
      >
        <Plus />{{ t("Preparation", "Vorbereitung") }}</button
      ><button class="primary">{{ t("Save", "Speichern") }}</button>
    </form></template
  >
</template>
