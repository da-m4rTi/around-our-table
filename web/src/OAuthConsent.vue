<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { Check, Languages } from "lucide-vue-next";
import { actor, busy, data, error, isAdmin, send, t } from "./store";
import AgentPermissions from "./AgentPermissions.vue";

defineEmits<{ language: [] }>();
const endpoint = location.pathname + location.search;
const preview = ref<{
  name: string;
  callback: string;
  nonce: string;
  scopes: string[];
}>();
const grants = ref<string[]>([]);
const pending = ref(false);
const failed = ref(false);
const ready = computed(() => !!preview.value?.scopes.length && !pending.value);

async function authorize(decision?: "allow" | "deny") {
  if (pending.value || !isAdmin.value) return;
  pending.value = true;
  try {
    let body;
    if (decision && preview.value) {
      body = new URLSearchParams({ decision, nonce: preview.value.nonce });
      for (const grant of grants.value) body.append("scope", grant);
    }
    const response = await fetch(endpoint, {
      method: body ? "POST" : "GET",
      body,
      headers: { Accept: "application/json", "X-CSRFToken": data.value.csrf },
      cache: "no-store",
      redirect: "error",
      mode: "same-origin",
    });
    if (!response.ok) throw Error();
    const result = await response.json();
    if (decision) {
      if (
        !preview.value ||
        !result.redirect.startsWith(preview.value.callback + "?")
      )
        throw Error();
      window.location.replace(result.redirect);
      return;
    }
    preview.value = result;
  } catch {
    failed.value = true;
  }
  pending.value = false;
}

onMounted(() => authorize());
</script>

<template>
  <main class="wrap consent">
    <div class="row heading">
      <div class="inline brand">
        <img src="/mark.svg" width="48" alt="" />Around<br />Our Table
      </div>
      <button class="subtle" @click="$emit('language')">
        <Languages /> {{ t("Deutsch", "English") }}
      </button>
    </div>
    <section class="card">
      <span class="kicker"
        >{{ t("Signed in as", "Angemeldet als") }} {{ actor.name }}</span
      >
      <h1>{{ t("Connect assistant", "Assistenten verbinden") }}</h1>
      <template v-if="!isAdmin">
        <p>
          {{
            t(
              "Only a household administrator can approve access.",
              "Nur ein Admin eures Haushalts kann den Zugang freigeben.",
            )
          }}
        </p>
        <button class="primary" :disabled="busy" @click="send('logout')">
          {{ t("Sign in as an admin", "Als Admin anmelden") }}
        </button>
        <p v-if="error" role="alert">{{ error }}</p>
      </template>
      <p v-else-if="failed" role="alert">
        {{
          t(
            "This request is invalid or has expired. Start the connection again in your assistant.",
            "Die Anfrage ist ungültig oder abgelaufen. Starte die Verbindung in deinem Assistenten erneut.",
          )
        }}
      </p>
      <template v-else-if="preview">
        <p>
          <bdi>{{ preview.name }}</bdi>
          {{
            t(
              "wants access to your household. Only approve if you started this connection yourself.",
              "möchte auf euren Haushalt zugreifen. Gib den Zugang nur frei, wenn du diese Verbindung selbst gestartet hast.",
            )
          }}
        </p>
        <small
          >{{ t("Return to", "Zurück zu") }}
          <bdi>{{ preview.callback }}</bdi></small
        >
        <form @submit.prevent="authorize('allow')">
          <AgentPermissions
            v-if="preview.scopes.length"
            v-model="grants"
            :scopes="preview.scopes"
          />
          <p v-else role="alert">
            {{
              t(
                "None of the requested tasks are enabled. Check this assistant's permissions first.",
                "Keine der angefragten Aufgaben ist freigegeben. Prüfe zuerst die Rechte des Assistenten.",
              )
            }}
          </p>
          <div class="row">
            <button
              type="button"
              class="secondary"
              :disabled="pending"
              @click="authorize('deny')"
            >
              {{ t("Deny", "Ablehnen") }}
            </button>
            <button
              type="submit"
              class="primary"
              :disabled="!ready || !grants.length"
            >
              <Check />{{ t("Allow access", "Zugriff erlauben") }}
            </button>
          </div>
        </form>
      </template>
      <p v-else role="status">
        {{ t("Checking request…", "Anfrage wird geprüft…") }}
      </p>
    </section>
  </main>
</template>

<style scoped>
.consent {
  max-width: 580px;
  padding-block: 24px;
}
.heading {
  margin-bottom: 16px;
}
h1 {
  margin-top: 6px;
  font-size: clamp(1.8rem, 5vw, 2.4rem);
}
bdi {
  font-weight: 700;
}
p {
  margin-bottom: 8px;
}
@media (max-width: 440px) {
  form .row {
    flex-direction: column-reverse;
    align-items: stretch;
    gap: 8px;
  }
}
</style>
