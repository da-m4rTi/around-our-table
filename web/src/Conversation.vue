<script setup lang="ts">
import { ref, computed } from "vue";
import { Send, RefreshCw } from "lucide-vue-next";
import {
  data as d,
  send,
  t,
  person,
  recipe,
  event,
  topic,
  stamp,
  load,
} from "./store";
const text = ref(""),
  agent = ref(false),
  reply = ref("");
const names = computed(() => [
  ...new Set([
    "family",
    d.value.key,
    topic.value,
    ...d.value.messages.map((m) => m.topic),
  ]),
]);
const title = (key: string) =>
  key === "family"
    ? t("Family chat", "Familienchat")
    : key.startsWith("event/")
      ? event(key.slice(6))?.name
      : key.startsWith("recipe/")
        ? recipe(key.slice(7))?.name
        : key;
const thread = computed(() =>
  d.value.messages.filter((m) => m.topic === topic.value),
);
async function post() {
  if (
    await send("message", {
      text: text.value,
      ask: agent.value,
      topic: topic.value,
      reply: reply.value,
    })
  ) {
    text.value = "";
    reply.value = "";
  }
}
</script>
<template>
  <h2>{{ t("Family chat", "Familienchat") }}</h2>
  <div class="row">
    <select
      v-model="topic"
      @change="reply = ''"
      :aria-label="t('Topic', 'Thema')"
    >
      <option v-for="id in names" :value="id">
        {{ title(id) || id }}
      </option></select
    ><button class="icon" aria-label="Refresh" @click="load(d.key)">
      <RefreshCw />
    </button>
  </div>
  <p class="hint">
    {{
      t(
        "Everyone at home and connected chat agents can read this thread.",
        "Der Haushalt und verbundene Chatagenten können hier mitlesen.",
      )
    }}
  </p>
  <div class="thread">
    <div
      v-for="msg in thread"
      class="bubble"
      :class="{ mine: msg.author === d.actor }"
    >
      <small
        >{{ msg.agent ? "Agent" : person(msg.author)?.name }} ·
        {{ stamp(msg.at) }}</small
      >
      <blockquote v-if="msg.reply">
        {{ thread.find((m) => m.id === msg.reply)?.text }}
      </blockquote>
      <p>{{ msg.text }}</p>
      <button
        class="link"
        @click="
          reply = msg.id;
          agent = msg.agent;
        "
      >
        {{ t("Reply", "Antworten") }}
      </button>
    </div>
  </div>
  <form @submit.prevent="post">
    <div class="notice" v-if="reply">
      {{ thread.find((m) => m.id === reply)?.text }}
      <button class="link" type="button" @click="reply = ''">×</button>
    </div>
    <textarea
      v-model="text"
      required
      :placeholder="t('Message…', 'Nachricht …')"
      maxlength="5000"
    />
    <div class="row">
      <label class="inline"
        ><input type="checkbox" v-model="agent" />{{
          t("Ask an agent", "Agenten fragen")
        }}</label
      ><button class="primary"><Send />{{ t("Send", "Senden") }}</button>
    </div>
  </form>
</template>
