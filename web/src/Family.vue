<script setup lang="ts">
import { ref } from "vue";
import {
  Plus,
  Settings,
  ChevronRight,
  PartyPopper,
  LogOut,
  MessageCircle,
  UsersRound,
  RefreshCw,
} from "lucide-vue-next";
import {
  type Obj,
  data as d,
  actor,
  planner,
  member,
  isAdmin,
  send,
  t,
  labels,
  modal,
  open,
  selected as sel,
  chat,
  go,
  stamp,
  lang,
  format,
} from "./store";
import { tags, dayPlus } from "./util";
defineProps<{ dialog?: boolean }>();
const s = sel.value,
  creating = modal.value === "person";
const role = ref("managed"),
  username = ref(""),
  password = ref(""),
  tablet = ref(d.value.tablet),
  slots = ref(d.value.slots.join(", ")),
  zone = ref(d.value.zone);
const profile = ref<Obj>({
  name: s.name || "",
  language: s.language || lang.value,
  avatar: s.avatar || "🌻",
  diet: s.diet || "any",
  portion: s.portion || 1,
  away: s.away || [],
  missing: s.missing || [],
});
const values = ref<Obj>({});
for (const k of ["allergies", "avoid", "likes", "dislikes"])
  values.value[k] = (s[k] || []).join(", ");
function save() {
  const info = { ...profile.value };
  for (const k in values.value) info[k] = tags(values.value[k]);
  send(
    creating ? "person" : "profile",
    {
      id: s.id,
      role: role.value,
      username: username.value,
      password: password.value,
      profile: info,
    },
    true,
  );
}
</script>
<template>
  <template v-if="!dialog">
    <div class="row heading">
      <h1>{{ t("Your household", "Euer Haushalt") }}</h1>
      <button class="secondary" v-if="isAdmin" @click="open('settings')">
        <Settings />{{ t("Settings", "Einstellungen") }}
      </button>
    </div>
    <div class="split">
      <div>
        <div class="card">
          <div class="row">
            <h3>{{ t("Family", "Familie") }}</h3>
            <button class="link" v-if="isAdmin" @click="open('person')">
              <Plus />{{ t("Add profile", "Profil anlegen") }}
            </button>
          </div>
          <button
            v-for="p in d.people"
            class="sideItem row"
            :disabled="!(isAdmin || (member && p.id === actor.id))"
            @click="open('profile', p)"
          >
            <span class="avatar">{{ p.avatar }}</span
            ><span
              ><b>{{ p.name }}</b
              ><small>{{ labels[p.role] }}</small></span
            ><ChevronRight />
          </button>
        </div>
        <div class="card section">
          <button class="sideItem row" @click="go('events')">
            <PartyPopper /><span>{{
              t("Occasions & menus", "Feste und Menüs")
            }}</span
            ><ChevronRight />
          </button>
          <button class="sideItem row" @click="chat()">
            <MessageCircle /><span>{{ t("Family chat", "Familienchat") }}</span
            ><ChevronRight />
          </button>
          <button class="sideItem row" @click="open('account')">
            <UsersRound /><span>{{
              t("Switch profile", "Profil wechseln")
            }}</span
            ><ChevronRight />
          </button>
        </div>
      </div>
      <aside>
        <div class="card">
          <h3>{{ t("Agent activity", "Agentenaufträge") }}</h3>
          <p class="hint">
            {{
              t(
                "Requests wait here until an external agent connects.",
                "Anfragen warten hier, bis sich ein externer Agent verbindet.",
              )
            }}
          </p>
          <div class="line" v-for="j in d.jobs.slice().reverse()">
            <div class="row">
              <b>{{ labels[j.kind] }}</b
              ><small>{{ labels[j.state] }}</small>
            </div>
            <small>{{ stamp(j.at) }}</small>
            <button
              v-if="planner && j.state === 'failed'"
              class="link"
              @click="send('retry', { id: j.id })"
            >
              <RefreshCw />{{ t("Try again", "Erneut versuchen") }}</button
            ><button
              v-if="planner && ['pending', 'working'].includes(j.state)"
              class="link"
              @click="send('cancel_request', { id: j.id })"
            >
              {{ t("Cancel", "Abbrechen") }}
            </button>
          </div>
        </div>
        <div class="card section" v-if="isAdmin">
          <h3>{{ t("Connected agents", "Verbundene Agenten") }}</h3>
          <p v-if="!d.agents.length">
            {{
              t(
                "No agents connected. Use the private setup command in the installation guide.",
                "Noch keine Agenten verbunden. Das Einrichten erfolgt über den lokalen Befehl in der Installationsanleitung.",
              )
            }}
          </p>
          <div class="row line" v-for="a in d.agents">
            <span
              >{{ a.application__name
              }}<small>{{ a.grants.join(", ") }}</small></span
            ><button class="link" @click="send('revoke', { id: a.id })">
              {{ t("Revoke", "Entziehen") }}
            </button>
          </div>
        </div>
      </aside>
    </div>
  </template>
  <template v-else-if="modal === 'account'"
    ><h2>{{ actor.avatar }} {{ actor.name }}</h2>
    <p>{{ labels[d.role] }}</p>
    <button v-if="member" class="link" @click="open('profile', actor)">
      {{ t("Edit profile", "Profil bearbeiten") }}
    </button>
    <template v-if="d.tablet && (planner || !member)"
      ><h3 class="section">{{ t("Shared tablet", "Familientablet") }}</h3>
      <p>
        {{
          t(
            "Switching ends personal access. Sign in again to plan or approve.",
            "Wechseln beendet den persönlichen Zugriff. Für die Planung oder Freigabe erneut anmelden.",
          )
        }}
      </p>
      <button
        class="sideItem row"
        v-for="p in d.people"
        @click="send('switch', { id: p.id }, true)"
      >
        <span class="avatar">{{ p.avatar }}</span
        ><span>{{ p.name }}</span
        ><ChevronRight /></button
    ></template>
    <button class="secondary wide section" @click="send('logout', {}, true)">
      <LogOut />{{ t("Sign out", "Abmelden") }}
    </button>
  </template>
  <template v-else-if="modal === 'settings'">
    <h2>{{ t("Household settings", "Haushaltseinstellungen") }}</h2>
    <form
      @submit.prevent="
        send('household', { tablet, zone, slots: tags(slots) }, true)
      "
    >
      <label
        >{{ t("Meals · comma separated", "Mahlzeiten · mit Komma trennen")
        }}<input v-model="slots" required
      /></label>
      <label
        >{{ t("Time zone", "Zeitzone") }}<input v-model="zone" required
      /></label>
      <label class="inline"
        ><input type="checkbox" v-model="tablet" />{{
          t(
            "Allow quick profile switching on trusted tablets",
            "Schnellen Wechsel auf Familientablets erlauben",
          )
        }}</label
      >
      <p class="hint">
        {{
          t(
            "Tablet access permits voting and sharing wishes under any visible name.",
            "Auf dem Familientablet kann jeder unter den angezeigten Namen abstimmen und Wünsche äußern.",
          )
        }}
      </p>
      <button class="primary">{{ t("Save settings", "Speichern") }}</button>
    </form></template
  >
  <template v-else>
    <h2>
      {{
        creating
          ? t("Add profile", "Profil anlegen")
          : t("Edit profile", "Profil bearbeiten")
      }}
    </h2>
    <form @submit.prevent="save">
      <div class="cols">
        <label
          >{{ t("Display name", "Anzeigename")
          }}<input v-model="profile.name" required /></label
        ><label
          >Avatar<select v-model="profile.avatar">
            <option
              v-for="a in [
                '🌿',
                '🌻',
                '🍊',
                '🍒',
                '🫐',
                '🦊',
                '🐻',
                '🐧',
                '🐨',
                '🐝',
                '🥑',
                '🌵',
              ]"
            >
              {{ a }}
            </option>
          </select></label
        >
      </div>
      <template v-if="creating"
        ><label
          >{{ t("Role", "Rolle")
          }}<select v-model="role">
            <option
              v-for="r in ['managed', 'member', 'planner', 'admin']"
              :value="r"
            >
              {{ labels[r] }}
            </option>
          </select></label
        >
        <div class="cols" v-if="role !== 'managed'">
          <label
            >{{ t("Username", "Benutzername")
            }}<input v-model="username" autocomplete="off" required /></label
          ><label
            >{{ t("Password", "Passwort")
            }}<input
              v-model="password"
              type="password"
              minlength="10"
              autocomplete="new-password"
              required
          /></label></div
      ></template>
      <div class="cols">
        <label
          >{{ t("Language", "Sprache")
          }}<select v-model="profile.language">
            <option value="en">English</option>
            <option value="de">Deutsch</option>
          </select></label
        >
        <label
          >{{ t("Serving size", "Portionsgröße")
          }}<input
            type="number"
            step=".1"
            min=".1"
            v-model="profile.portion"
            required
        /></label>
      </div>
      <label
        >{{ t("Diet", "Ernährungsweise")
        }}<select v-model="profile.diet">
          <option v-for="i in ['any', 'vegetarian', 'vegan']" :value="i">
            {{ labels[i] }}
          </option>
        </select></label
      >
      <p class="hint">
        {{
          t(
            "Separate entries with commas. Planning agents receive names and meal preferences.",
            "Einträge mit Komma trennen. Planungsagenten erhalten Namen und Essensvorgaben.",
          )
        }}
      </p>
      <label
        v-for="(label, key) in {
          allergies: t(
            'Allergies and intolerances',
            'Allergien und Unverträglichkeiten',
          ),
          avoid: t('Excluded ingredients', 'Ausgeschlossene Zutaten'),
          likes: t('Favorites', 'Lieblingsgerichte'),
          dislikes: t('Dislikes', 'Abneigungen'),
        }"
        >{{ label }}<input v-model="values[key]"
      /></label>
      <b>{{ t("Usually away", "In der Regel abwesend") }}</b>
      <div class="inline">
        <label v-for="i in 7" class="inline"
          ><input v-model="profile.away" type="checkbox" :value="i - 1" />{{
            format(dayPlus(d.key, i - 1), { weekday: "short" })
          }}</label
        >
      </div>
      <div class="inline">
        <label v-for="slot in d.slots" class="inline"
          ><input type="checkbox" :value="slot" v-model="profile.missing" />{{
            slot
          }}</label
        >
      </div>
      <button class="primary">
        {{ t("Save profile", "Profil speichern") }}
      </button>
    </form></template
  >
</template>
