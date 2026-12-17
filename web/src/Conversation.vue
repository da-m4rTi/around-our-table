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
const title = computed(() => {
  const key = topic.value;
  if (key === "family") return t("Family chat", "Familienchat");
  if (key.startsWith("event/"))
    return `${t("Occasion chat", "Chat zum Fest")}: ${event(key.slice(6))?.name || t("Occasion", "Fest")}`;
  if (key.startsWith("recipe/"))
    return `${t("Recipe chat", "Chat zum Rezept")}: ${recipe(key.slice(7))?.name || t("Recipe", "Rezept")}`;
  if (key.startsWith("shopping/"))
    return `${t("Shopping chat", "Chat zum Einkauf")}: ${key.slice(9)}`;
  if (/^\d{4}-\d{2}-\d{2}$/.test(key))
    return `${t("Weekly chat", "Wochenchat")}: ${key}`;
  return t("Conversation", "Unterhaltung");
});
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
  <h2>{{ title }}</h2>
  <div class="row">
    <button
      class="icon"
      :aria-label="t('Refresh', 'Neu laden')"
      @click="load(d.key)"
    >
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
        >{{ msg.agent ? msg.name || "Agent" : person(msg.author)?.name }} ·
        {{ stamp(msg.at) }}</small
      >
      <small v-if="msg.webhook">{{
        msg.webhook === "failed"
          ? t(
              "Agent notification failed",
              "Agenten-Benachrichtigung fehlgeschlagen",
            )
          : msg.webhook === "pending"
            ? t(
                "Sending agent notification",
                "Agenten-Benachrichtigung wird gesendet",
              )
            : t("Agent notified", "Agent benachrichtigt")
      }}</small>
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
