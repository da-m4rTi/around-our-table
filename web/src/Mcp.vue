<script setup lang="ts">
import { ref } from "vue";
import {
  ArrowLeft,
  BellRing,
  Bot,
  Check,
  ChevronDown,
  Copy,
  KeyRound,
  Plus,
  ShieldOff,
  SlidersHorizontal,
} from "lucide-vue-next";
import { data, go, open, stamp, t } from "./store";
import { permissions } from "./mcp";
const bearer = ref(true);
const copied = ref(false);
function isExpired(expiry?: string) {
  return !expiry || Date.parse(expiry) <= Date.now();
}
const address = ref<HTMLInputElement>();
async function copyAddress() {
  try {
    await navigator.clipboard.writeText(data.value.mcp.resource);
    copied.value = true;
  } catch {
    address.value?.focus();
    address.value?.select();
  }
}
</script>
<template>
  <button class="link" @click="go('more')">
    <ArrowLeft />{{ t("Household", "Haushalt") }}
  </button>
  <div class="row heading">
    <h1>{{ t("AI assistants", "KI-Assistenten") }}</h1>
  </div>
  <div :class="data.agents.length ? 'split' : 'welcome-access'">
    <section class="card">
      <h2>
        {{
          data.agents.length
            ? t("Connect an assistant", "Assistenten verbinden")
            : t("Connect your first assistant", "Ersten Assistenten verbinden")
        }}
      </h2>
      <p>
        {{
          t(
            "Add an MCP server in your assistant and enter these details.",
            "Füge in deinem Assistenten einen MCP-Server hinzu und trage diese Werte ein.",
          )
        }}
      </p>
      <dl>
        <dt>Name</dt>
        <dd>around-our-table</dd>
        <dt>{{ t("Type", "Typ") }}</dt>
        <dd>Streamable HTTP</dd>
        <dt>Auth</dt>
        <dd>
          <div class="methods" role="group" aria-label="Auth">
            <button :aria-pressed="bearer" @click="bearer = true">
              Bearer token
            </button>
            <button :aria-pressed="!bearer" @click="bearer = false">
              OAuth
            </button>
          </div>
        </dd>
      </dl>
      <div class="address">
        <label
          >URL<input
            ref="address"
            readonly
            :value="data.mcp.resource"
            @focus="address?.select()"
        /></label>
        <button class="secondary" @click="copyAddress">
          <template v-if="copied"
            ><Check />{{ t("Copied", "Kopiert") }}</template
          >
          <template v-else
            ><Copy />{{ t("Copy URL", "URL kopieren") }}</template
          >
        </button>
      </div>
      <template v-if="bearer">
        <p>
          {{
            t(
              "Choose Bearer token in your assistant. Create a token here, paste it into the token field and save. Leave Headers blank.",
              "Wähle im Assistenten „Bearer token“. Erstelle hier einen Token, füge ihn ins Token-Feld ein und speichere. Lass „Headers“ leer.",
            )
          }}
        </p>
        <button class="primary" @click="open('agent_token_create')">
          <KeyRound />{{ t("Create bearer token", "Bearer-Token erstellen") }}
        </button>
      </template>
      <p v-else>
        {{
          t(
            "Leave the other fields blank and save. In the browser, sign in as an admin and choose what your assistant can do.",
            "Lass die übrigen Felder leer und speichere. Melde dich im Browser als Admin an und wähle, wobei dein Assistent helfen darf.",
          )
        }}
      </p>
      <details>
        <summary class="row">
          {{
            t(
              "Does your assistant need manual access details?",
              "Braucht dein Assistent manuelle Zugangsdaten?",
            )
          }}
          <ChevronDown />
        </summary>
        <p>
          {{
            t(
              "If you already have a copy, you can keep using it. Keep it private like a password.",
              "Wenn du schon eine Kopie hast, kannst du sie weiterverwenden. Schütze sie wie ein Passwort.",
            )
          }}
        </p>
        <button class="secondary" @click="open('agent_create')">
          <Plus />{{ t("Set up access", "Zugang erstellen") }}
        </button>
      </details>
    </section>
    <section v-if="data.agents.length" class="clients">
      <article class="card" v-for="a in data.agents" :key="a.id">
        <div class="inline identity">
          <Bot class="bot" />
          <h2>{{ a.application__name }}</h2>
        </div>
        <small v-if="a.is_bearer" :class="{ revoke: isExpired(a.expires_at) }">
          <template v-if="isExpired(a.expires_at)">{{
            t("Bearer token expired", "Bearer-Token abgelaufen")
          }}</template>
          <template v-else
            >{{ t("Bearer token valid until", "Bearer-Token gültig bis") }}
            {{ stamp(a.expires_at) }}</template
          >
        </small>
        <small v-else>{{
          a.application__client_type === "public"
            ? t("Connected via browser", "Im Browser verbunden")
            : t("Manual access", "Manueller Zugang")
        }}</small>
        <p>{{ t("Can help with", "Darf helfen bei") }}</p>
        <ul class="inline">
          <li
            v-for="permission in permissions.filter((p) =>
              a.grants.includes(p.key),
            )"
            :key="permission.key"
            class="tag inline"
          >
            <component :is="permission.icon" />{{ permission.name }}
          </li>
        </ul>
        <details>
          <summary class="row">
            {{ t("Manage access", "Zugang verwalten") }} <ChevronDown />
          </summary>
          <div class="controls">
            <button class="link" @click="open('agent_update', a)">
              <SlidersHorizontal />{{
                t("Edit name and permissions", "Name und Rechte ändern")
              }}
            </button>
            <button class="link" @click="open('agent_webhook', a)">
              <BellRing />{{
                a.webhook_configured
                  ? t("Webhook settings", "Webhook-Einstellungen")
                  : t("Configure webhook", "Webhook einrichten")
              }}
            </button>
            <button
              v-if="a.is_bearer"
              class="link"
              @click="open('agent_token_rotate', a)"
            >
              <KeyRound />{{ t("Replace token", "Token ersetzen") }}
            </button>
            <button
              v-else-if="a.application__client_type === 'confidential'"
              class="link"
              @click="open('agent_rotate', a)"
            >
              <KeyRound />{{
                t("Replace access details", "Zugangsdaten ersetzen")
              }}
            </button>
            <button class="link revoke" @click="open('revoke', a)">
              <ShieldOff />{{ t("Remove access", "Zugang entziehen") }}
            </button>
          </div>
        </details>
      </article>
    </section>
  </div>
</template>
<style scoped>
dl,
.address {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 8px 18px;
}
.methods {
  display: inline-flex;
  background: var(--sage);
  border-radius: 24px;
  padding: 3px;
  gap: 2px;
}
.methods button {
  border-radius: 24px;
  padding: 9px 13px;
  font-size: 0.91rem;
}
.methods button[aria-pressed="true"] {
  background: var(--green);
  color: white;
}
dl {
  align-items: center;
}
@media (max-width: 380px) {
  .methods button {
    padding-inline: 8px;
  }
}
dt {
  color: var(--muted);
}
dd {
  margin: 0;
  font-weight: 650;
}
.address {
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 8px;
}
.address input {
  font-size: 0.93rem;
}
@media (max-width: 560px) {
  .address {
    grid-template-columns: 1fr;
  }
}
.welcome-access {
  max-width: 640px;
}

.bot {
  width: 52px;
  height: 52px;
  padding: 12px;
  border-radius: 16px;
  background: var(--sage);
}
h2 {
  font-size: 1.65rem;
}
.clients {
  display: grid;
  gap: 16px;
  min-width: 0;
}
.identity {
  flex-wrap: nowrap;
}
.identity h2 {
  min-width: 0;
}
article p {
  margin: 20px 0 8px;
  font-size: 0.9rem;
}
ul {
  padding: 0;
  margin: 0;
  gap: 8px;
}
li {
  margin: 0;
  gap: 6px;
  padding: 8px 12px;
}
li svg {
  width: 16px;
  height: 16px;
}
details {
  border-top: 1px solid var(--line);
  padding-top: 8px;
  margin-bottom: -8px;
}
summary {
  min-height: 44px;
  color: var(--green);
  font-size: 0.94rem;
}
summary::-webkit-details-marker {
  display: none;
}
details[open] summary svg {
  transform: rotate(180deg);
}
.controls {
  display: grid;
  justify-items: start;
  gap: 4px;
  padding: 4px 0 10px;
}
.controls button {
  text-align: left;
}
.revoke {
  color: #983f20;
}
</style>
