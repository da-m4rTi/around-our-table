<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { Check, Copy, LockKeyhole } from "lucide-vue-next";
import { stamp, t } from "./store";
import type { ClientConfig } from "./mcp";

const props = defineProps<{ credentials: ClientConfig }>();
const emit = defineEmits<{ done: [] }>();
const bearer = computed(() =>
  "bearer_token" in props.credentials ? props.credentials : undefined,
);
const text = computed(
  () =>
    bearer.value?.bearer_token ?? JSON.stringify(props.credentials, null, 2),
);
const copied = ref(false),
  failed = ref(false),
  manual = ref(false);
const box = ref<HTMLTextAreaElement>();

async function copy() {
  try {
    await navigator.clipboard.writeText(text.value);
    copied.value = true;
    failed.value = false;
    manual.value = false;
  } catch {
    failed.value = true;
  }
}

async function selectText() {
  manual.value = true;
  await nextTick();
  box.value?.focus();
  box.value?.select();
}
</script>
<template>
  <div class="handoff">
    <p v-if="copied" role="status" class="success">
      <Check />{{
        bearer
          ? t("Token copied", "Token kopiert")
          : t("Access details copied", "Zugangsdaten kopiert")
      }}
    </p>
    <p v-else-if="bearer">
      {{
        t(
          "Copy the token before closing. You can only see it here once.",
          "Kopiere den Token jetzt. Nach dem Schließen kannst du ihn nicht mehr abrufen.",
        )
      }}
    </p>
    <p v-else>
      {{
        t(
          "Copy the access details before closing. They’re only available here once.",
          "Kopiere die Zugangsdaten jetzt. Nach dem Schließen kannst du sie nicht mehr abrufen.",
        )
      }}
    </p>
    <p v-if="bearer">
      {{
        t(
          "Choose Bearer token under Auth. Paste the copied value as is and save.",
          "Wähle bei „Auth“ die Option „Bearer token“. Füge die Kopie unverändert ins Token-Feld ein und speichere.",
        )
      }}
      <small
        >{{ t("Valid until", "Gültig bis") }}
        {{ stamp(bearer.expires_at) }}</small
      >
    </p>
    <p v-else>
      {{
        t(
          "Paste the copy into your assistant’s connection settings for Around Our Table.",
          "Füge die Kopie in den Verbindungseinstellungen deines Assistenten für Around Our Table ein.",
        )
      }}
    </p>
    <div class="notice">
      <LockKeyhole />{{
        t(
          "Keep these details private like a password. Never paste them into a chat.",
          "Schütze die Zugangsdaten wie ein Passwort. Füge sie nie in einen Chat ein.",
        )
      }}
    </div>
    <button
      v-if="!manual"
      :class="copied ? 'link' : 'primary wide'"
      @click="copy"
    >
      <Copy />{{
        copied
          ? t("Copy again", "Erneut kopieren")
          : bearer
            ? t("Copy token", "Token kopieren")
            : t("Copy access details", "Zugangsdaten kopieren")
      }}
    </button>
    <div v-if="failed">
      <p role="alert">
        {{
          t(
            "Your browser blocked copying. You can show the access details and copy them yourself.",
            "Dein Browser hat das Kopieren blockiert. Du kannst die Zugangsdaten anzeigen und selbst kopieren.",
          )
        }}
      </p>
      <button class="secondary" v-if="!manual" @click="selectText">
        {{
          bearer
            ? t("Show token", "Token anzeigen")
            : t("Show access details", "Zugangsdaten anzeigen")
        }}
      </button>
      <textarea
        v-else
        ref="box"
        readonly
        :rows="bearer ? 3 : 6"
        spellcheck="false"
        autocomplete="off"
        :aria-label="bearer ? 'Token' : t('Access details', 'Zugangsdaten')"
        :value="text"
        @focus="box?.select()"
      />
    </div>
    <button
      v-if="copied || manual"
      class="primary wide finish"
      @click="emit('done')"
    >
      <Check />{{ t("Done", "Fertig") }}
    </button>
  </div>
</template>
<style scoped>
.success,
.notice {
  display: flex;
  gap: 10px;
}
.success {
  color: var(--green);
  font-weight: 700;
  align-items: center;
}
.notice {
  align-items: flex-start;
  font-size: 0.92rem;
}
.finish {
  margin-top: 12px;
}
</style>
