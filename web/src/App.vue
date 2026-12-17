<script setup lang="ts">
import { ref, onMounted, watch, nextTick } from "vue";
import {
  Sun,
  CalendarDays,
  BookOpen,
  ShoppingBasket,
  Menu,
  MessagesSquare,
  ChevronDown,
  ChevronRight,
  ChevronLeft,
  X,
  RefreshCw,
  ArrowRight,
  Languages,
} from "lucide-vue-next";
import {
  data as d,
  isAdmin,
  send,
  actor,
  load,
  t,
  lang,
  go,
  modal,
  page,
  busy,
  notice,
  error,
  chat,
  weekLabel,
  nextWeek,
  open,
} from "./store";
import Today from "./Today.vue";
import Plan from "./Plan.vue";
import Recipes from "./Recipes.vue";
import Shopping from "./Shopping.vue";
import Family from "./Family.vue";
import Mcp from "./Mcp.vue";
import AgentDialog from "./AgentDialog.vue";
import Conversation from "./Conversation.vue";
import Occasions from "./Occasions.vue";
import OAuthConsent from "./OAuthConsent.vue";
const connecting = location.pathname === "/oauth/authorize";
if (
  connecting &&
  !localStorage.getItem("language") &&
  navigator.language.startsWith("de")
)
  lang.value = "de";
const username = ref(""),
  password = ref(""),
  code = ref(""),
  name = ref(""),
  starter = ref(true);
const dialog = ref<HTMLDialogElement>();
const tabs = [
  ["today", Sun, "Today", "Heute"],
  ["plan", CalendarDays, "Plan", "Plan"],
  ["recipes", BookOpen, "Recipes", "Rezepte"],
  ["shopping", ShoppingBasket, "Shopping", "Einkauf"],
  ["more", Menu, "More", "Mehr"],
] as const;
const access = async () => {
  if (
    await send(d.value.setup ? "setup" : "login", {
      username: username.value,
      password: password.value,
      code: code.value,
      profile: { name: name.value, language: lang.value },
      starter: starter.value,
    })
  ) {
    password.value = "";
    code.value = "";
  }
};
watch(modal, async (val) => {
  await nextTick();
  if (val) {
    dialog.value?.showModal();
    dialog.value?.scrollTo(0, 0);
  } else dialog.value?.close();
});
onMounted(async () => {
  await load();
  if (actor.value && !localStorage.getItem("selectedLanguage"))
    lang.value = actor.value.language;
  if (connecting) return;
  setInterval(() => {
    if (
      actor.value &&
      !busy.value &&
      (!modal.value || modal.value === "chat") &&
      !document.hidden &&
      !["INPUT", "TEXTAREA", "SELECT"].includes(
        document.activeElement?.tagName || "",
      )
    )
      load(d.value.key, true);
  }, 18000);
});
function closeDialog() {
  if (!busy.value || page.value !== "mcp") modal.value = "";
}
function language() {
  lang.value = t("de", "en");
  localStorage.setItem("selectedLanguage", lang.value);
}
</script>
<template>
  <div v-if="!actor" class="welcome">
    <div class="welcomePhoto">
      <div>
        <img src="/mark.svg" alt="" width="58" /><strong
          >Around<br />Our Table</strong
        >
      </div>
    </div>
    <div class="welcomeForm">
      <button class="subtle lang" @click="language">
        <Languages /> {{ t("Deutsch", "English") }}
      </button>
      <form v-if="d.setup || d.login" @submit.prevent="access">
        <span class="kicker">{{
          t("Around Our Table", "Around Our Table")
        }}</span>
        <h1>
          {{
            d.setup
              ? t("Set your table", "Dein Familientisch")
              : t("Welcome back", "Willkommen zurück")
          }}
        </h1>
        <p>
          {{
            d.setup
              ? t(
                  "Create the first household administrator.",
                  "Richte den ersten Admin für deinen Haushalt ein.",
                )
              : connecting
                ? t(
                    "Sign in as an admin to connect your assistant.",
                    "Melde dich als Admin an, um deinen Assistenten zu verbinden.",
                  )
                : t(
                    "Sign in to your family cookbook.",
                    "Melde dich bei eurem Familienkochbuch an.",
                  )
          }}
        </p>
        <template v-if="d.setup"
          ><label
            >{{ t("Private setup code", "Privater Einrichtungscode")
            }}<input type="password" v-model="code" autocomplete="off" required
          /></label>
          <label
            >{{ t("Display name", "Anzeigename")
            }}<input v-model="name" required /></label
        ></template>
        <label
          >{{ t("Username", "Benutzername")
          }}<input v-model="username" required autocomplete="username"
        /></label>
        <label
          >{{ t("Password", "Passwort")
          }}<input
            v-model="password"
            type="password"
            required
            :maxlength="d.setup ? 256 : undefined"
            :autocomplete="d.setup ? 'new-password' : 'current-password'"
        /></label>
        <label class="inline" v-if="d.setup"
          ><input type="checkbox" v-model="starter" />{{
            t("Include five starter recipes", "Fünf Beispielrezepte hinzufügen")
          }}</label
        >
        <button class="primary wide" :disabled="busy">
          {{
            d.setup
              ? t("Create household", "Haushalt erstellen")
              : t("Sign in", "Anmelden")
          }}<ArrowRight />
        </button>
      </form>
      <p v-if="error" class="alert" role="alert">
        {{ error }}
        <button class="link" @click="load()">
          {{ t("Refresh", "Neuladen") }}
        </button>
      </p>
    </div>
  </div>
  <OAuthConsent v-else-if="connecting" @language="language" />
  <template v-else>
    <header>
      <div class="wrap bar">
        <button class="brand" @click="go('today')">
          <img src="/mark.svg" width="48" alt="" /><span
            >Around<br />Our Table</span
          >
        </button>
        <nav>
          <button
            v-for="[id, icon, en, de] in tabs"
            :key="id"
            :aria-current="
              page === id || (['events', 'mcp'].includes(page) && id === 'more')
                ? 'page'
                : undefined
            "
            @click="go(id)"
          >
            <component :is="icon" />{{ t(en, de) }}
          </button>
        </nav>
        <div class="actions">
          <button class="icon" aria-label="English / Deutsch" @click="language">
            {{ lang.toUpperCase() }}</button><button
            class="icon"
            :aria-label="t('Family chat', 'Familienchat')"
            @click="chat()"
          >
            <MessagesSquare /></button
          ><button class="account" @click="open('account')">
            <span class="avatar">{{ actor.avatar }}</span><span>{{
              actor.name
            }}</span
            ><ChevronDown />
          </button>
        </div>
      </div>
    </header>
    <main class="wrap">
      <div class="alert" role="alert" v-if="error && !modal">
        {{ error }}
        <button @click="load(d.key)" class="link">
          <RefreshCw />{{ t("Refresh", "Neu laden") }}
        </button>
      </div>
      <div
        class="row heading"
        v-if="['plan', 'shopping', 'recipes', 'events'].includes(page)"
      >
        <h1>
          {{
            page === "plan"
              ? t("Meal plan", "Essensplan")
              : page === "shopping"
                ? t("Shopping", "Einkauf")
                : page === "events"
                  ? t("Occasions", "Feste")
                  : t("Cookbook", "Kochbuch")
          }}
        </h1>
        <div v-if="page !== 'recipes'" class="weekSelector">
          <button
            class="icon"
            :aria-label="t('Previous week', 'Vorige Woche')"
            @click="nextWeek(-1)"
          >
            <ChevronLeft /></button
          ><button class="link" @click="load()">{{ weekLabel }}</button
          ><button
            class="icon"
            :aria-label="t('Next week', 'Nächste Woche')"
            @click="nextWeek(1)"
          >
            <ChevronRight />
          </button>
        </div>
      </div>
      <Today v-if="page === 'today'" />
      <Plan v-if="page === 'plan'" />
      <Recipes v-if="page === 'recipes'" />
      <Shopping v-if="page === 'shopping'" />
      <Family v-if="page === 'more'" />
      <Mcp v-if="isAdmin && page === 'mcp'" />
      <Occasions v-if="page === 'events'" />
    </main>
    <dialog
      ref="dialog"
      @cancel.prevent="closeDialog"
      @click.self="closeDialog"
    >
      <div class="inside" v-if="modal">
        <button
          class="icon close"
          :aria-label="t('Close', 'Schließen')"
          :disabled="busy && page === 'mcp'"
          @click="closeDialog"
        >
          <X />
        </button>
        <Recipes
          v-if="['recipe', 'edit', 'cook', 'import'].includes(modal)"
          :key="modal"
          dialog
        />
        <Plan
          v-if="
            ['meal', 'review', 'attendance', 'wish', 'left', 'move'].includes(
              modal,
            )
          "
          :key="modal"
          dialog
        />
        <Family
          v-if="
            [
              'account',
              'account_manage',
              'profile',
              'person',
              'settings',
            ].includes(modal)
          "
          :key="modal"
          dialog
        />
        <AgentDialog
          v-if="isAdmin && (modal.startsWith('agent_') || modal === 'revoke')"
          :key="modal"
        />
        <Conversation v-if="modal === 'chat'" />
        <Shopping
          v-if="['item', 'basket'].includes(modal)"
          :key="modal"
          dialog
        />
        <Occasions v-if="modal === 'event'" dialog />
        <div v-if="error" class="alert" role="alert">
          {{ error }}
          <button
            class="link"
            @click="
              modal = '';
              load(d.key);
            "
          >
            {{ t("Reload", "Neu laden") }}
          </button>
        </div>
      </div>
    </dialog>
    <div class="toast" role="status" v-if="notice">{{ notice }}</div>
  </template>
</template>
