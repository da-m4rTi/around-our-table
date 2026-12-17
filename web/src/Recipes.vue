<script setup lang="ts">
import { ref, computed } from "vue";
import {
  Plus,
  Trash2,
  Sparkles,
  Search,
  Heart,
  ChefHat,
  Check,
  MessagesSquare,
  Clock,
  UsersRound,
  Star,
} from "lucide-vue-next";
import {
  type Obj,
  data as d,
  planner,
  week,
  send,
  t,
  labels,
  modal,
  open,
  selected as sel,
  recipes,
  recipe,
  problem,
  ask,
  chat,
  member,
  upload,
  toast,
} from "./store";
import { photo, tags, amount } from "./util";
import Dish from "./Dish.vue";
defineProps<{ dialog?: boolean }>();
const q = ref(""),
  fav = ref(false),
  diet = ref(""),
  step = ref(0),
  text = ref(""),
  file = ref<File>(),
  uploading = ref(false);
const filtered = computed(() =>
  recipes.value.filter(
    (r) =>
      (!fav.value || r.favorites.includes(d.value.actor)) &&
      (!diet.value ||
        r.diet === diet.value ||
        (diet.value === "vegetarian" && r.diet === "vegan")) &&
      [r.name, ...r.tags, ...r.ingredients.map((i) => i.name)]
        .join(" ")
        .toLowerCase()
        .includes(q.value.toLowerCase()),
  ),
);
const raw = sel.value;
const ingredient = () => ({ name: "", qty: 1, unit: "g" });
const r = ref<Obj>({
  name: raw.name || "",
  image: raw.image || "",
  minutes: raw.minutes || 30,
  serves: raw.serves || 4,
  diet: raw.diet || "any",
  ingredients: raw.ingredients || [ingredient()],
  steps: raw.steps || [""],
  allergens: raw.allergens || [],
  tags: raw.tags || [],
  variants: raw.variants || "",
  source: raw.source || "",
  reviewed: raw.reviewed || false,
});
const allergens = ref(r.value.allergens.join(", ")),
  categories = ref(r.value.tags.join(", ")),
  steps = ref(r.value.steps.join("\n"));
const servings = ref(
  week.value.meals.find((m) => m.day === d.value.today && m.recipe === raw.id)
    ?.portions || r.value.serves,
);
const draft = computed(() => d.value.recipes.filter((i) => i.draft));
async function save() {
  if (uploading.value) return;
  uploading.value = true;
  try {
    let asset;
    if (file.value) {
      asset = await upload(file.value);
      if (!asset) return;
    }
    if (modal.value === "import") {
      await ask("import", text.value, "recipes", asset?.id);
      return;
    }
    const form = {
      ...r.value,
      steps: steps.value
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean),
      tags: tags(categories.value),
      allergens: tags(allergens.value),
      image: asset?.url || r.value.image,
    };
    if (await send("recipe", { id: raw.id || "", recipe: form }, true))
      toast(t("Recipe saved", "Rezept gespeichert"));
  } finally {
    uploading.value = false;
  }
}
</script>
<template>
  <template v-if="!dialog">
    <div class="row">
      <div class="inline">
        <label class="search"
          ><Search /><input
            v-model="q"
            :placeholder="
              t('Search dishes or ingredients', 'Gericht oder Zutat suchen')
            " /></label
        ><select :aria-label="t('Diet', 'Ernährung')" v-model="diet">
          <option value="">{{ t("All dishes", "Alle Gerichte") }}</option>
          <option value="vegetarian">{{ labels.vegetarian }}</option>
          <option value="vegan">Vegan</option></select
        ><button
          class="icon"
          :aria-pressed="fav"
          :aria-label="t('Favorites', 'Favoriten')"
          @click="fav = !fav"
        >
          <Heart />
        </button>
      </div>
      <div class="inline" v-if="member">
        <button class="secondary" @click="open('import')">
          <Sparkles />{{ t("Create with AI", "Mit KI erstellen") }}</button
        ><button class="primary" @click="open('edit')">
          <Plus />{{ t("Add recipe", "Neues Rezept") }}
        </button>
      </div>
    </div>
    <template v-if="draft.length"
      ><h3 class="section">{{ t("Awaiting review", "Zur Prüfung") }}</h3>
      <div class="grid"><Dish v-for="i in draft" :key="i.id" :r="i" /></div
    ></template>
    <div class="grid section">
      <Dish v-for="i in filtered" :key="i.id" :r="i" />
    </div>
    <p v-if="!filtered.length">
      {{ t("No matching recipes.", "Keine passenden Rezepte.") }}
    </p>
  </template>
  <template v-else-if="modal === 'import'">
    <h2>{{ t("Create with AI", "Mit KI erstellen") }}</h2>
    <p>
      {{
        t(
          "Send a recipe idea, text, photo or link to a connected planning agent for a draft.",
          "Idee, Rezepttext, Foto oder Link für einen Entwurf an einen verbundenen Planungsagenten schicken.",
        )
      }}
    </p>
    <form @submit.prevent="save">
      <textarea
        v-model="text"
        rows="6"
        :required="!file"
        maxlength="12000"
      ></textarea
      ><label
        >{{ t("Photo", "Foto")
        }}<input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          @change="
            file = ($event.target as HTMLInputElement).files?.[0]
          " /></label
      ><button class="primary" :disabled="uploading">
        {{ t("Request draft", "Entwurf anfordern") }}
      </button>
    </form>
  </template>
  <template v-else-if="modal === 'edit'">
    <h2>
      {{
        raw.id
          ? t("Edit recipe", "Rezept bearbeiten")
          : t("New recipe", "Neues Rezept")
      }}
    </h2>
    <form
      @submit.prevent="save"
      @input="
        ($event.target as HTMLInputElement).type !== 'checkbox' &&
        (r.reviewed = false)
      "
    >
      <label
        >{{ t("Dish name", "Gericht")
        }}<input v-model="r.name" required maxlength="100"
      /></label>
      <div class="cols">
        <label
          >{{ t("Servings", "Portionen")
          }}<input
            v-model="r.serves"
            type="number"
            step=".1"
            min=".1"
            required /></label
        ><label
          >{{ t("Minutes", "Minuten")
          }}<input v-model="r.minutes" type="number" min="1" required
        /></label>
      </div>
      <label
        >{{ t("Diet", "Ernährungsweise")
        }}<select v-model="r.diet">
          <option v-for="i in ['any', 'vegetarian', 'vegan']" :value="i">
            {{ labels[i] }}
          </option>
        </select></label
      >
      <b>{{ t("Ingredients", "Zutaten") }}</b>
      <div
        class="ingredient"
        v-for="(item, index) in r.ingredients"
        :key="index"
      >
        <input
          :aria-label="t('Ingredient', 'Zutat')"
          v-model="item.name"
          required
          :placeholder="t('Name', 'Zutat')"
        /><input
          :aria-label="t('Quantity', 'Menge')"
          v-model="item.qty"
          type="number"
          step="any"
          min=".00001"
          required
        /><input
          :aria-label="t('Unit', 'Einheit')"
          v-model="item.unit"
          required
        /><button
          type="button"
          class="icon"
          :aria-label="t('Remove', 'Entfernen')"
          @click="r.ingredients.splice(index, 1)"
          :disabled="r.ingredients.length < 2"
        >
          <Trash2 />
        </button>
      </div>
      <button
        type="button"
        class="secondary"
        @click="r.ingredients.push(ingredient())"
      >
        <Plus />{{ t("Ingredient", "Zutat") }}
      </button>
      <label
        >{{
          t(
            "Instructions · one step per line",
            "Zubereitung · ein Schritt je Zeile",
          )
        }}<textarea required v-model="steps" rows="5" />
      </label>
      <label
        >{{ t("Variations", "Varianten") }}<textarea v-model="r.variants" />
      </label>
      <label
        >{{ t("Categories · comma separated", "Kategorien · mit Komma trennen")
        }}<input v-model="categories"
      /></label>
      <label>{{ t("Source", "Quelle") }}<input v-model="r.source" /></label>
      <label
        >{{ t("Cover photo", "Titelbild")
        }}<input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          @change="file = ($event.target as HTMLInputElement).files?.[0]"
      /></label>
      <label
        >{{ t("Allergens · comma separated", "Allergene · mit Komma trennen")
        }}<input v-model="allergens"
      /></label>
      <label class="inline"
        ><input type="checkbox" v-model="r.reviewed" />{{
          t(
            "I have checked the ingredients, diet and allergens.",
            "Ich habe Zutaten, Ernährungsweise und Allergene geprüft.",
          )
        }}</label
      >
      <p v-if="raw.id" class="small">
        {{
          t(
            "Published meals keep their original recipe.",
            "Bestätigte Mahlzeiten behalten ihre Rezeptversion.",
          )
        }}
      </p>
      <button class="primary" :disabled="uploading">
        <Check />{{ t("Save recipe", "Rezept speichern") }}
      </button>
    </form>
  </template>
  <template v-else>
    <div class="photoTop pic" v-if="r.image" :style="photo(r.image)"></div>
    <h2>{{ r.name }}</h2>
    <div class="inline small">
      <Clock />{{ r.minutes }} min<UsersRound />{{ r.serves }}
      <span class="tag">{{ labels[r.diet] }}</span>
    </div>
    <p class="alert" v-if="!r.reviewed">{{ problem("review") }}</p>
    <p v-if="r.allergens.length">
      {{ t("Allergens", "Allergene") }} · {{ r.allergens.join(", ") }}
    </p>
    <p class="hint">
      {{
        t(
          "Always check product labels and individual restrictions.",
          "Produktangaben und individuelle Einschränkungen stets prüfen.",
        )
      }}
    </p>
    <div v-if="modal === 'cook'" class="cooking">
      <div class="kicker">{{ step + 1 }} / {{ r.steps.length }}</div>
      <h2>{{ r.steps[step] }}</h2>
      <div class="row">
        <button class="secondary" :disabled="!step" @click="step--">
          {{ t("Back", "Zurück") }}</button><button
          class="primary"
          @click="step < r.steps.length - 1 ? step++ : open('recipe', raw)"
        >
          {{
            step < r.steps.length - 1
              ? t("Next", "Weiter")
              : t("Finish", "Fertig")
          }}
        </button>
      </div>
    </div>
    <template v-else>
      <div class="inline">
        <button v-if="member" class="secondary" @click="open('edit', raw)">
          {{
            raw.draft || !r.reviewed
              ? t("Review recipe", "Rezept prüfen")
              : t("Edit", "Bearbeiten")
          }}
        </button>
        <button v-if="!raw.draft" class="primary" @click="open('cook', raw)">
          <ChefHat />{{ t("Cook", "Kochen") }}
        </button>
        <button
          v-if="
            !raw.draft && member && !week.closed && !week.board.includes(raw.id)
          "
          class="secondary"
          @click="send('suggest', { id: raw.id }, true)"
        >
          {{ t("Add to vote", "Zur Wahl stellen") }}
        </button>
        <button
          v-if="!raw.draft && planner"
          class="secondary"
          @click="open('meal', { recipe: raw.id })"
        >
          {{ t("Plan", "Einplanen") }}
        </button>
        <button
          class="icon"
          aria-label="Chat"
          @click="chat('recipe/' + raw.id)"
        >
          <MessagesSquare />
        </button>
      </div>
    </template>
    <div class="row section">
      <h3>{{ t("Ingredients", "Zutaten") }}</h3>
      <label class="inline"
        >{{ t("Servings", "Portionen")
        }}<input
          class="qty"
          type="number"
          min=".1"
          step=".1"
          v-model="servings"
      /></label>
    </div>
    <div class="line row" v-for="i in r.ingredients">
      <span>{{ i.name }}</span><b
        >{{ amount((i.qty * servings) / r.serves) }} {{ i.unit }}</b
      >
    </div>
    <template v-if="modal === 'recipe'"
      ><h3 class="section">{{ t("Method", "Zubereitung") }}</h3>
      <ol>
        <li v-for="i in r.steps">{{ i }}</li>
      </ol>
      <p>{{ r.variants }}</p>
      <p class="hint">{{ r.source }}</p>
      <div class="inline">
        <button
          class="icon"
          v-for="n in 5"
          :aria-label="n + t(' stars', ' Sterne')"
          @click="send('rate', { id: raw.id, value: n })"
        >
          <Star
            color="#b76a21"
            :fill="recipe(raw.id).stars[d.actor] >= n ? '#efb645' : 'none'"
          />
        </button></div
    ></template>
  </template>
</template>
