<script setup lang="ts">
import { computed, ref } from "vue";
import {
  Plus,
  ShoppingBasket,
  Trash2,
  ArrowRight,
  Sparkles,
} from "lucide-vue-next";
import {
  type Obj,
  data as d,
  selected as sel,
  planner,
  week,
  send,
  t,
  labels,
  modal,
  open,
  ask,
  member,
  stamp,
  go,
  chat,
} from "./store";
import { amount } from "./util";
defineProps<{ dialog?: boolean }>();
const item = ref({ name: "", qty: 1, unit: t("pcs", "Stück") });
const list = computed(() =>
  [...d.value.list].sort((a, b) => Number(a.done) - Number(b.done)),
);
const refs = ref<string[]>([]);
const c = computed(() => d.value.carts[sel.value.client]);
const money = (n: number, b: Obj) =>
  new Intl.NumberFormat(undefined, {
    style: "currency",
    currency: b.currency,
  }).format(n / 100);
const delta = (row: Obj) =>
  row.qty - (c.value.basket.items.find((i) => i.ref === row.ref)?.qty || 0);
</script>
<template>
  <div v-if="!dialog" class="split">
    <section>
      <div class="row">
        <h3>
          {{ list.filter((i) => i.done).length }} / {{ list.length }}
          {{ t("collected", "erledigt") }}
        </h3>
        <button v-if="member" class="primary" @click="open('item')">
          <Plus />{{ t("Add item", "Hinzufügen") }}
        </button>
      </div>
      <div class="notice row" v-if="week.draft">
        {{ t("Draft changes are pending.", "Entwurf noch unbestätigt.")
        }}<button class="link" @click="go('plan')">
          {{ t("View plan", "Zum Plan") }}<ArrowRight />
        </button>
      </div>
      <div class="card section">
        <p v-if="!list.length">
          {{
            t(
              "Publish a meal plan or add your first item.",
              "Bestätige einen Plan oder füge den ersten Artikel hinzu.",
            )
          }}
        </p>
        <label
          v-for="row in list"
          :key="row.id"
          class="shopline"
          :class="{ completed: row.done }"
        >
          <input
            type="checkbox"
            :checked="row.done"
            :disabled="!member"
            @change="send('tick', { id: row.id })"
          /><span
            ><b>{{ row.name }}</b
            ><small>{{
              row.sources.map((x) => labels[x] || x).join(" · ")
            }}</small></span
          ><b>{{ amount(row.qty) }} {{ row.unit }}</b></label
        >
      </div>
      <div class="row section">
        <h3>{{ t("Staples", "Grundbedarf") }}</h3>
        <button
          v-if="planner"
          class="secondary"
          @click="open('item', { basic: true })"
        >
          <Plus />{{ t("Add staple", "Neu") }}
        </button>
      </div>
      <p class="hint">
        {{
          t(
            "Repeat weekly. Skip items you have enough of.",
            "Wöchentlich wiederholen. Vorhandenes für diese Woche auslassen.",
          )
        }}
      </p>
      <div v-for="i in d.basics" class="line row">
        <b>{{ i.qty }} {{ i.unit }} · {{ i.name }}</b>
        <div class="inline" v-if="planner">
          <button class="link" @click="send('skip', { id: i.id })">
            {{
              week.skip.includes(i.id)
                ? t("Include", "Aufnehmen")
                : t("Skip this week", "Diese Woche genug")
            }}</button
          ><button
            class="icon"
            aria-label="Remove"
            @click="send('remove_item', { id: i.id, basic: true })"
          >
            <Trash2 />
          </button>
        </div>
      </div>
      <details v-if="week.manual.length && member">
        <summary>{{ t("Manual entries", "Manuelle Einträge") }}</summary>
        <div class="row" v-for="i in week.manual">
          {{ i.name }} · {{ i.qty }} {{ i.unit
          }}<button
            class="icon"
            aria-label="Remove"
            @click="send('remove_item', { id: i.id })"
          >
            <Trash2 />
          </button>
        </div>
      </details>
    </section>
    <aside class="card side">
      <button class="link" @click="chat('shopping/' + d.key)">
        {{ t("Discuss shopping", "Einkauf besprechen") }}
      </button>
      <h3>
        <ShoppingBasket /> {{ t("External baskets", "Externe Warenkörbe") }}
      </h3>
      <p>
        {{
          t(
            "A connected agent can suggest products. Approve changes here and check out at the shop.",
            "Ein verbundener Agent kann Produkte vorschlagen. Änderungen hier bestätigen und beim Händler bestellen.",
          )
        }}
      </p>
      <button class="primary" v-if="planner" @click="ask('basket')">
        <Sparkles />{{ labels.basket }}
      </button>
      <section v-for="(b, id) in d.carts" :key="id" class="section">
        <h3>{{ b.basket.provider }}</h3>
        <small>{{ stamp(b.at) }} · {{ b.basket.window }}</small>
        <div v-for="row in b.basket.items" class="row line">
          <span>{{ row.qty }} × {{ row.name }} · {{ row.unit }}</span
          ><b>{{ money(row.qty * row.price, b.basket) }}</b>
        </div>
        <p v-if="!b.basket.items.length">
          {{ t("Empty basket", "Leerer Warenkorb") }}
        </p>
        <p v-if="b.basket.total != null">
          <b
            >{{ t("Total", "Summe") }} ·
            {{ money(b.basket.total, b.basket) }}</b
          >
        </p>
        <div v-if="b.action" class="notice">
          {{ labels[b.action.status]
          }}<button
            v-if="planner && b.action.status === 'uncertain'"
            class="link"
            @click="send('resolve', { client: id, id: b.action.id })"
          >
            {{ t("Checked at shop", "Beim Händler geprüft") }}
          </button>
        </div>
        <button
          v-if="
            planner && b.offer?.week === d.key && b.action?.status !== 'ready'
          "
          class="secondary"
          @click="open('basket', { client: id })"
        >
          {{ t("Review products", "Produkte prüfen") }}
        </button>
      </section>
    </aside>
  </div>
  <template v-else-if="modal === 'item'"
    ><h2>
      {{
        sel.basic
          ? t("Add staple", "Grundbedarf")
          : t("Add item", "Artikel ergänzen")
      }}
    </h2>
    <form
      @submit.prevent="send(sel.basic ? 'basic' : 'manual', { item }, true)"
    >
      <label
        >{{ t("Name", "Name") }}<input v-model="item.name" required
      /></label>
      <div class="cols">
        <label
          >{{ t("Quantity", "Menge")
          }}<input
            v-model="item.qty"
            type="number"
            step="any"
            min=".00001"
            required /></label
        ><label
          >{{ t("Unit", "Einheit") }}<input v-model="item.unit" required
        /></label>
      </div>
      <button class="primary">{{ t("Add", "Hinzufügen") }}</button>
    </form></template
  >
  <template v-else-if="c?.offer">
    <h2>{{ t("Review products", "Produkte prüfen") }}</h2>
    <p>
      {{
        t(
          "Only missing packs of selected products will be added.",
          "Nur fehlende Packungen der ausgewählten Produkte werden ergänzt.",
        )
      }}
    </p>
    <label class="line inline" v-for="row in c.offer.products"
      ><input
        type="checkbox"
        v-model="refs"
        :value="row.ref"
        :disabled="!row.available || delta(row) <= 0 || delta(row) > 50"
      /><span
        >{{ row.name }} · {{ row.unit }} · {{ money(row.price, c.basket)
        }}<small
          >{{
            row.available
              ? "+" + Math.max(delta(row), 0) + " → " + row.qty
              : t("Unavailable", "Nicht verfügbar")
          }}
          · {{ row.alternatives.join(", ") }}</small
        ></span
      ></label
    >
    <div class="inline">
      <button
        class="primary"
        :disabled="!refs.length"
        @click="
          send('approve', { id: c.offer.id, client: sel.client, refs }, true)
        "
      >
        {{ t("Approve selected additions", "Auswahl freigeben") }}</button
      ><button
        class="link"
        @click="send('discard_offer', { client: sel.client }, true)"
      >
        {{ t("Discard", "Verwerfen") }}
      </button>
    </div></template
  >
</template>
