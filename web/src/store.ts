import { ref, computed, watch } from "vue";
import { dayPlus } from "./util";
export type Obj = Record<string, any>;
const snapshot = ref<Obj>({});
export const busy = ref(false),
  page = ref("today"),
  modal = ref(""),
  lang = ref(localStorage.getItem("language") || "en");
// Keep the server snapshot intact when the language changes on this device.
export const data = computed<Obj>(() => {
  const state = snapshot.value;
  const texts = state.recipeTexts?.[lang.value];
  if (!texts) return state;

  const translateLine = (row: Obj) => {
    const first = row.origins[0];
    const label = first && texts[first.recipe]?.ingredients[first.index];
    return {
      ...row,
      name: label?.name ?? row.name,
      unit: label?.unit ?? row.unit,
      sources: row.sources.map((name: string, index: number) => {
        const origin = row.origins[index];
        return (origin && texts[origin.recipe]?.name) ?? name;
      }),
    };
  };
  return {
    ...state,
    recipes: state.recipes.map((r) =>
      texts[r.id] ? { ...r, ...texts[r.id] } : r,
    ),
    list: state.list.map(translateLine),
    preview: state.preview.map(translateLine),
  };
});
export const notice = ref(""),
  error = ref(""),
  topic = ref(""),
  actor = computed(() =>
    data.value.people?.find((p) => p.id === data.value.actor),
  );
export const t = (en: string, de: string) => (lang.value === "de" ? de : en);
export const week = computed(() => data.value.week);
export const days = computed(() =>
  Array.from({ length: 7 }, (_, i) => dayPlus(data.value.key, i)),
);
export const rows = computed<Obj[]>(() => week.value.draft ?? week.value.meals);
export const isAdmin = computed(() => data.value.role === "admin"),
  planner = computed(() => isAdmin.value || data.value.role === "planner"),
  member = computed(() => data.value.role !== "managed");
export const recipes = computed<Obj[]>(() =>
  data.value.recipes.filter((r) => !r.draft && !r.archived),
);
export const recipe = (id: string) =>
  data.value.recipes.find((r) => r.id === id);
export const person = (id: string) =>
  data.value.people.find((p) => p.id === id);
export const event = (id: string) => data.value.events.find((e) => e.id === id);
export const format = (
  day: string,
  options: Intl.DateTimeFormatOptions = { day: "numeric", month: "short" },
) =>
  new Intl.DateTimeFormat(t("en-GB", "de-DE"), {
    ...options,
    timeZone: "UTC",
  }).format(new Date(day + "T12:00Z"));
export const weekLabel = computed(
  () =>
    format(data.value.key) +
    " – " +
    format(days.value[6], { day: "numeric", month: "short", year: "numeric" }),
);
export const stamp = (iso: string) =>
  new Date(iso).toLocaleString(t("en-GB", "de-DE"), {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: data.value.zone,
  });
export const labels = computed<Obj>(() => ({
  cook: t("Cook", "Kochen"),
  leftovers: t("Leftovers", "Reste"),
  out: t("Eating out", "Auswärts"),
  away: t("Nobody home", "Abwesend"),
  open: t("Open", "Offen"),
  spontaneous: t("Decide later", "Spontan"),
  any: t("No restriction", "Keine Vorgabe"),
  vegetarian: t("Vegetarian", "Vegetarisch"),
  vegan: t("Vegan", "Vegan"),
  admin: t("Administrator", "Administration"),
  planner: t("Planner", "Planung"),
  member: t("Member", "Mitglied"),
  managed: t("Managed profile", "Verwaltetes Profil"),
  suggest: t("Suggest dishes", "Gerichte vorschlagen"),
  plan: t("Draft a menu", "Woche planen"),
  import: t("Create a recipe", "Rezept erstellen"),
  menu: t("Plan an occasion", "Fest planen"),
  basket: t("Prepare basket", "Warenkorb vorbereiten"),
  reply: t("Chat", "Chat"),
  pending: t("Waiting for agent", "Wartet auf Agent"),
  working: t("In progress", "In Arbeit"),
  complete: t("Complete", "Fertig"),
  failed: t("Failed", "Fehlgeschlagen"),
  webhook_pending: t("Sending notification", "Benachrichtigung wird gesendet"),
  webhook_sent: t("Agent notified", "Agent benachrichtigt"),
  webhook_failed: t("Notification failed", "Benachrichtigung fehlgeschlagen"),
  cancelled: t("Cancelled", "Abgebrochen"),
  sent: t(
    "Sent once • awaiting verification",
    "Übermittelt • Prüfung ausstehend",
  ),
  uncertain: t("Check at the shop before closing", "Bitte beim Händler prüfen"),
  verified: t("Quantities verified", "Mengen bestätigt"),
  ready: t("Approved", "Freigegeben"),
  changed: t("Changed or expired", "Geändert oder abgelaufen"),
  closed: t("Closed", "Abgeschlossen"),
  manual: t("Added by hand", "Manuell"),
  basic: t("Staple", "Grundbedarf"),
}));
export const problem = (code: string) =>
  ({
    credentials: t(
      "Check your sign-in details or setup code.",
      "Anmeldedaten oder Einrichtungscode prüfen.",
    ),
    password: t(
      "Enter a password of up to 256 characters.",
      "Bitte ein Passwort mit höchstens 256 Zeichen eingeben.",
    ),
    stale: t(
      "Someone made a change. Reload and review before saving.",
      "Es gab eine Änderung. Bitte aktualisieren und Eingaben prüfen.",
    ),
    denied: t(
      "Sign in with the required permissions.",
      "Mit den erforderlichen Rechten anmelden.",
    ),
    blocked: t(
      "Resolve the highlighted meals before approval.",
      "Markierte Mahlzeiten vor der Freigabe prüfen.",
    ),
    review: t(
      "Review the recipe ingredients and allergens first.",
      "Bitte Zutaten und Allergene im Rezept prüfen.",
    ),
    conflict: t(
      "Conflicts with a dietary restriction.",
      "Konflikt mit einer Ernährungsvorgabe.",
    ),
    absent: t("An attendee is away.", "Eine Person ist abwesend."),
    portions: t(
      "Check servings and participants.",
      "Portionen und Teilnahme prüfen.",
    ),
    remains: t(
      "Check the source and available leftovers.",
      "Herkunft und Menge der Reste prüfen.",
    ),
    occupied: t(
      "This person already has a meal in that slot.",
      "Dieser Termin ist bereits belegt.",
    ),
    empty: t("Choose the people who will eat.", "Teilnehmer auswählen."),
    duplicate: t("Already exists.", "Bereits vorhanden."),
    last_admin: t(
      "At least one active administrator must remain.",
      "Mindestens ein aktives Administratorkonto muss erhalten bleiben.",
    ),
    self_deactivate: t(
      "You cannot deactivate your own account.",
      "Das eigene Konto kann nicht deaktiviert werden.",
    ),
    event: t("Review the event date.", "Datum des Festes prüfen."),
    closed: t("Voting is closed.", "Abstimmung geschlossen."),
    stale_cart: t(
      "Request a fresh basket before approving.",
      "Bitte einen neuen Warenkorb anfordern.",
    ),
    photo: t(
      "Use JPEG, PNG or WebP up to 8 MB and 20 megapixels.",
      "JPEG, PNG oder WebP bis 8 MB und 20 Megapixel wählen.",
    ),
    slow: t("Try again in one minute.", "In einer Minute erneut versuchen."),
    offline: t(
      "No connection. Please refresh to check what was saved.",
      "Keine Verbindung. Bitte nach dem Laden den Stand prüfen.",
    ),
    login: t("Sign in again.", "Bitte neu anmelden."),
  })[code] ||
  t(
    "Check your entries and try again.",
    "Bitte Eingaben prüfen und erneut versuchen.",
  );
watch(
  lang,
  (value) => {
    document.documentElement.lang = value;
    localStorage.setItem("language", value);
  },
  { immediate: true },
);
watch(modal, () => {
  error.value = "";
});
let token = "",
  sequence = 0,
  timer: number;
export function toast(text: string) {
  notice.value = text;
  clearTimeout(timer);
  timer = window.setTimeout(() => (notice.value = ""), 3400);
}
export function go(next: string) {
  modal.value = "";
  error.value = "";
  page.value = next;
  window.scrollTo(0, 0);
}
export function chat(context = "family") {
  topic.value = context;
  modal.value = "chat";
}
export const selected = ref<Obj>({});
export function open(name: string, row: Obj = {}) {
  selected.value = JSON.parse(JSON.stringify(row));
  modal.value = name;
}
export async function load(key = "", silent = false) {
  const n = ++sequence;
  try {
    const res = await fetch("/api/state" + (key ? "?week=" + key : ""), {
      cache: "no-store",
    });
    const json = await res.json();
    if (n !== sequence) return;
    if (json.error && json.error !== "login") throw Error();
    if (
      silent &&
      ((modal.value && modal.value !== "chat") ||
        data.value.actor !== json.actor)
    )
      return;
    token = json.csrf;
    snapshot.value = json.error ? { login: true } : json;
    if (!silent) error.value = "";
  } catch {
    if (!silent) error.value = problem("offline");
  }
}
export async function send(
  action: string,
  params: Obj = {},
  close = false,
  receive?: (result: Obj) => void,
) {
  if (busy.value) return false;
  busy.value = true;
  error.value = "";
  sequence++;
  const s = data.value;
  try {
    const result = await fetch("/api/state", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token },
      body: JSON.stringify({
        action,
        actor: s.actor,
        week: s.key,
        version: s.version,
        ...params,
      }),
    });
    const json = await result.json().catch(() => ({ error: "stale" }));
    if (!result.ok) {
      error.value = problem(json.error);
      return false;
    }
    // A one-time client secret belongs only to the requesting dialog.
    const { result: response, ...next } = json;
    token = next.csrf;
    snapshot.value = next;
    if (response && receive) receive(response);
    if (action === "profile" && params.id === s.actor)
      lang.value = actor.value.language;
    if (["setup", "switch", "login", "logout"].includes(action)) {
      go("today");
      if (actor.value) lang.value = actor.value.language;
    }
    if (close) modal.value = "";
    return true;
  } catch {
    error.value = problem("offline");
    return false;
  } finally {
    busy.value = false;
  }
}
export async function upload(file: File) {
  const body = new FormData();
  body.append("image", file);
  try {
    const res = await fetch("/api/photo", {
      method: "POST",
      body,
      headers: { "X-CSRFToken": token },
    });
    if (res.ok) return await res.json();
  } catch {}
  error.value = problem("photo");
}
export async function ask(
  kind: string,
  text = "",
  context = "",
  photo?: number,
) {
  if (await send("request", { kind, text, topic: context, photo }, true))
    toast(t("Queued for an external agent", "Für externen Agenten vorgemerkt"));
}
export const nextWeek = (n: number) => load(dayPlus(data.value.key, n * 7));
