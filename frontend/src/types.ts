export type Recipe = {
  id: string;
  name: string;
  source: "mealie" | "web" | "ai";
  image: string;
  url: string;
  servings: number;
  minutes: number;
  ingredients: string[];
  steps: string[];
  tags: string[];
  favorite: boolean;
  reason: string;
};
export type Day = {
  date: string;
  saved: Recipe[];
  draft: { locked: boolean; recipe: Recipe } | null;
};
export type Profile = {
  likes: string[];
  dislikes: string[];
  blocked: string[];
  favorites: string[];
  web: boolean;
  ai: boolean;
  repeat_days: number;
  servings: number;
  ready: boolean;
};
export type Vote = { rating: string; comment: string };
export type State = {
  week: Day[];
  profile: Profile;
  recipes: Recipe[];
  feedback: Record<string, Vote>;
  skipped: string[];
  demo: boolean;
  ai: boolean;
  model: string;
};
export type Suggestions = { options: Recipe[]; warnings: string[] };
export type Panel =
  | { kind: "settings" | "confirm" | "plan" }
  | { kind: "choose"; day: string }
  | { kind: "detail"; recipe: Recipe; day?: string; candidate?: boolean };
export const asDate = (date: string) => new Date(date + "T12:00:00");
export const iso = (date: Date) => date.toLocaleDateString("sv-SE");
export function add(date: string, n: number) {
  const d = asDate(date);
  d.setDate(d.getDate() + n);
  return iso(d);
}
export const weekday = (date: string) => {
  const s = asDate(date).toLocaleDateString("sv-SE", { weekday: "long" });
  return s[0].toUpperCase() + s.slice(1);
};
export const shortDate = (date: string) =>
  asDate(date)
    .toLocaleDateString("sv-SE", { day: "numeric", month: "short" })
    .replace(".", "");
export function weekNumber(date: string) {
  const thursday = asDate(add(date, 3));
  const jan1 = new Date(thursday.getFullYear(), 0, 1, 12);
  return 1 + Math.floor(Math.round((+thursday - +jan1) / 86400000) / 7);
}
export function toggle<T>(arr: T[], val: T) {
  return arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const res = await fetch("/api/" + path, {
    method,
    headers: { "X-Ratt-At-Oss": "1", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const value = await res.json().catch(() => null);
  if (!res.ok)
    throw Error(
      typeof value?.detail === "string"
        ? value.detail
        : "Det gick inte att utföra åtgärden. Kontrollera uppgifterna och försök igen.",
    );
  return value;
}
