import { computed } from "vue";
import { MessagesSquare, ShoppingBasket, Utensils } from "lucide-vue-next";
import { t } from "./store";

export type ClientConfig =
  | { bearer_token: string; expires_at: string }
  | {
      resource: string;
      token_endpoint: string;
      client_id: string;
      client_secret: string;
      scope: string;
    };

export const permissions = computed(() => [
  {
    key: "planning",
    icon: Utensils,
    name: t("Meal planning", "Essensplanung"),
    description: t(
      "Can see names, attendance, allergies and food preferences, import recipes and suggest meals.",
      "Darf Namen, Teilnahme, Allergien und Essenswünsche sehen, Rezepte importieren und Gerichte vorschlagen.",
    ),
  },
  {
    key: "shopping",
    icon: ShoppingBasket,
    name: t("Shopping", "Einkauf"),
    description: t(
      "Can read your list, suggest products and add approved items to the cart. You place the order and pay.",
      "Darf die Liste lesen, Produkte vorschlagen und freigegebene Artikel in den Warenkorb legen. Du bestellst und bezahlst selbst.",
    ),
  },
  {
    key: "chat",
    icon: MessagesSquare,
    name: t("Family chat", "Familienchat"),
    description: t(
      "Can read and reply to messages in shared conversations.",
      "Darf in gemeinsamen Unterhaltungen mitlesen und antworten.",
    ),
  },
]);
