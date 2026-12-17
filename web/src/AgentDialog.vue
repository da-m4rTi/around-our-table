<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { Check, KeyRound, ShieldOff } from "lucide-vue-next";
import { busy, data, modal, selected, send, t, toast, type Obj } from "./store";
import type { ClientConfig } from "./mcp";
import AgentPermissions from "./AgentPermissions.vue";
import McpCopy from "./McpCopy.vue";

const action = modal.value,
  agent = selected.value;
const isToken = action === "agent_token_create" || agent.is_bearer;
const editing = action === "agent_update";
const webhookEditing = action === "agent_webhook";
const creating = action === "agent_create" || action === "agent_token_create";
const title = computed(() =>
  editing
    ? t("Edit name and permissions", "Name und Rechte ändern")
    : isToken
      ? t("Create bearer token", "Bearer-Token erstellen")
      : t("Set up access", "Zugang erstellen"),
);
const name = ref<string>(agent.application__name || "");
const grants = ref<string[]>([...(agent.grants || [])]);
const webhookUrl = ref<string>(agent.webhook_url || "");
const webhookSecret = ref("");
const changedRights = computed(
  () =>
    action === "agent_update" &&
    (agent.grants.length !== grants.value.length ||
      grants.value.some((g) => !agent.grants.includes(g))),
);
const credentials = ref<ClientConfig>();
const heading = ref<HTMLElement>();

function clearSecret() {
  credentials.value = undefined;
}
onMounted(() => window.addEventListener("pagehide", clearSecret));
onBeforeUnmount(() => {
  window.removeEventListener("pagehide", clearSecret);
  clearSecret();
});

async function save() {
  const params: Obj = { id: agent.id };
  if (creating || editing) {
    params.name = name.value.trim();
    params.grants = grants.value;
  }
  if (webhookEditing) {
    params.webhook_url = webhookUrl.value.trim();
    params.webhook_secret = webhookSecret.value;
  }
  const ok = await send(action, params, false, (result) => {
    credentials.value = result as ClientConfig;
  });
  if (!ok) return;
  if (credentials.value) {
    await nextTick();
    heading.value?.focus();
    heading.value?.closest("dialog")?.scrollTo(0, 0);
  } else {
    modal.value = "";
    toast(
      action === "revoke"
        ? t("Access removed", "Zugang entzogen")
        : webhookEditing
          ? t("Webhook settings saved", "Webhook-Einstellungen gespeichert")
          : t("Changes saved", "Änderungen gespeichert"),
    );
  }
}
</script>
<template>
  <template v-if="credentials">
    <h2 tabindex="-1" ref="heading">
      {{ t("Access for", "Zugang für") }} {{ name }}
    </h2>
    <McpCopy :credentials="credentials" @done="modal = ''" />
  </template>
  <template v-else-if="creating || editing || webhookEditing">
    <h2>
      {{
        webhookEditing
          ? t("Configure Hermes webhook", "Hermes-Webhook einrichten")
          : title
      }}
    </h2>
    <p v-if="creating && isToken">
      {{ t("The token is valid for", "Der Token gilt für") }}
      {{ data.mcp.bearer_days }}
      {{
        t(
          "days. You can revoke it at any time.",
          "Tage. Du kannst ihn jederzeit sperren.",
        )
      }}
    </p>
    <form @submit.prevent="save">
      <label v-if="!webhookEditing"
        >{{ t("Assistant name", "Name des Assistenten") }}
        <input
          v-model="name"
          required
          maxlength="100"
          :placeholder="t('e.g. Menu planner', 'z. B. Menüplaner')"
        />
      </label>
      <template v-if="webhookEditing">
        <p>
          {{
            t(
              "Use an HTTPS Hermes route, or a private IPv4 LAN route on port 8644. The app sends IDs and topic metadata only. HTTP is unencrypted; use it only on a trusted LAN.",
              "Verwende eine HTTPS-Hermes-Route oder eine private IPv4-LAN-Adresse auf Port 8644. Die App sendet nur IDs und Themen. HTTP ist unverschlüsselt; nur in einem vertrauenswürdigen LAN verwenden.",
            )
          }}
        </p>
        <label
          >{{ t("Hermes webhook URL", "Hermes-Webhook-URL") }}
          <input
            v-model="webhookUrl"
            type="url"
            maxlength="2048"
            placeholder="https://hermes.example.com/webhooks/around-our-table"
          />
        </label>
        <label
          >{{ t("Shared HMAC secret", "Gemeinsamer HMAC-Schlüssel") }}
          <input
            v-model="webhookSecret"
            type="password"
            minlength="32"
            maxlength="512"
            autocomplete="new-password"
          />
        </label>
        <small v-if="agent.webhook_configured && webhookUrl.trim()">{{
          t(
            "Leave the secret blank to keep the current key. Clear the URL to disable notifications.",
            "Lass das Schlüsselfeld leer, um den bisherigen Schlüssel zu behalten. Eine leere URL deaktiviert Benachrichtigungen.",
          )
        }}</small>
        <small v-else-if="webhookUrl.trim()">{{
          t(
            "Use the same secret in this app and the Hermes route; use at least 32 characters.",
            "Trage denselben Schlüssel hier und in der Hermes-Route ein; mindestens 32 Zeichen.",
          )
        }}</small>
      </template>
      <AgentPermissions
        v-if="!webhookEditing"
        v-model="grants"
        :scopes="data.mcp.scopes"
      />
      <small v-if="!webhookEditing && !grants.length">{{
        t("Choose at least one task.", "Wähle mindestens eine Aufgabe.")
      }}</small>
      <small v-else-if="!webhookEditing && changedRights && isToken">{{
        t(
          "New permissions apply immediately. Keep using the same token.",
          "Die neuen Rechte gelten sofort. Der Token bleibt gleich.",
        )
      }}</small>
      <small
        v-else-if="!webhookEditing && changedRights && agent.application__client_type === 'public'"
        >{{
          t(
            "After saving, reconnect in your assistant to approve the new permissions.",
            "Verbinde den Assistenten nach dem Speichern erneut und bestätige die neuen Rechte.",
          )
        }}</small
      >
      <small v-else-if="!webhookEditing && changedRights">{{
        t(
          "After saving, update the permissions in your assistant’s settings too. Your existing password stays the same.",
          "Passe die Rechte nach dem Speichern auch in den Einstellungen deines Assistenten an. Das bisherige Passwort bleibt gültig.",
        )
      }}</small>
      <button
        class="primary"
        :disabled="
          busy ||
          (!webhookEditing && (!name.trim() || !grants.length)) ||
          (webhookEditing &&
            ((webhookUrl.trim() &&
              !agent.webhook_configured &&
              webhookSecret.length < 32) ||
              (webhookSecret.length > 0 && webhookSecret.length < 32)))
        "
      >
        <Check />{{
          webhookEditing
            ? t("Save webhook", "Webhook speichern")
            : editing
            ? t("Save changes", "Änderungen speichern")
            : isToken
              ? t("Create token", "Token erstellen")
              : title
        }}
      </button>
    </form>
  </template>
  <template v-else>
    <h2>
      {{
        action === "revoke"
          ? t("Remove access?", "Zugang entziehen?")
          : isToken
            ? t("Replace token?", "Token ersetzen?")
            : t("Replace access details?", "Zugangsdaten ersetzen?")
      }}
    </h2>
    <b>{{ name }}</b>
    <p>
      {{
        action === "revoke"
          ? t(
              "This assistant will immediately lose access to your household. To reconnect it, you’ll need to set up access again.",
              "Dieser Assistent verliert sofort den Zugriff auf euren Haushalt. Wenn du ihn wieder verbinden möchtest, musst du einen neuen Zugang erstellen.",
            )
          : isToken
            ? t(
                "The old token will stop working immediately. Paste the new token into your assistant and save.",
                "Der alte Token wird sofort ungültig. Hinterlege den neuen Token in deinem Assistenten und speichere.",
              )
            : t(
                "The old copy will stop working immediately. Only continue if you need to replace it. Save the new copy in your assistant’s settings.",
                "Die bisherige Kopie wird sofort ungültig. Ersetze sie nur, wenn du sie verloren oder versehentlich weitergegeben hast. Hinterlege die neue Kopie anschließend bei deinem Assistenten.",
              )
      }}
    </p>
    <div class="row">
      <button class="secondary" :disabled="busy" @click="modal = ''">
        {{ t("Cancel", "Abbrechen") }}
      </button>
      <button class="primary" :disabled="busy" @click="save">
        <template v-if="action === 'revoke'"
          ><ShieldOff />{{ t("Remove access", "Zugang entziehen") }}</template
        >
        <template v-else
          ><KeyRound />{{ t("Replace now", "Jetzt ersetzen") }}</template
        >
      </button>
    </div>
  </template>
</template>
