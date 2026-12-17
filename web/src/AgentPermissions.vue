<script setup lang="ts">
import { computed } from "vue";
import { permissions } from "./mcp";
import { t } from "./store";

const grants = defineModel<string[]>({ required: true });
const props = defineProps<{ scopes: string[] }>();
const choices = computed(() =>
  permissions.value.filter((p) => props.scopes.includes(p.key)),
);
</script>
<template>
  <fieldset>
    <legend>
      {{
        t(
          "What can this assistant help with?",
          "Wobei darf der Assistent helfen?",
        )
      }}
    </legend>
    <label
      v-for="option in choices"
      :key="option.key"
      class="choice"
      :class="{ active: grants.includes(option.key) }"
    >
      <input
        type="checkbox"
        v-model="grants"
        :value="option.key"
        :aria-label="option.name"
      />
      <span
        >{{ option.name }}<small>{{ option.description }}</small></span
      >
    </label>
  </fieldset>
</template>
<style scoped>
fieldset {
  padding: 0;
  border: 0;
  margin: 0;
  min-width: 0;
}
legend {
  font-weight: 700;
  padding: 0;
}
.choice {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 12px;
  border: 1px solid var(--line);
  padding: 14px;
  border-radius: 16px;
  cursor: pointer;
  margin-top: 8px;
}
.choice.active {
  background: var(--sage);
  border-color: #709276;
}
.choice input {
  margin: 1px 0;
}
.choice small {
  color: #536355;
  margin-top: 4px;
}
</style>
