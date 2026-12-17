export const dayPlus = (date: string, n: number) => {
  const d = new Date(date + "T12:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
export const monday = (date: string) =>
  dayPlus(date, -((new Date(date + "T12:00Z").getUTCDay() + 6) % 7));
export const tags = (txt: string) =>
  txt
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
export function photo(value?: string) {
  if (value === "pasta") return { backgroundImage: "url(/images/pasta.png)" };
  if (value?.startsWith("/api/photo/"))
    return { backgroundImage: "url(" + value + ")" };
  const pos = {
    pizza: "100% 0%",
    soup: "0% 0%",
    salad: "0% 100%",
    pancakes: "100% 100%",
  }[value || ""];
  if (pos)
    return {
      backgroundImage: "url(/images/recipes.png)",
      backgroundPosition: pos,
      backgroundSize: "202% 202%",
    };
  return {};
}
export const amount = (x: number) => Number(x.toFixed(3));
export function eligible(p: any, w: any, day: string, slot: string) {
  const entries = w.attendance.filter(
    (a) => a.day === day && a.person === p.id,
  );
  return (
    (entries.find((a) => a.slot === slot) ?? entries.find((a) => !a.slot))
      ?.present ??
    (!p.away.includes((new Date(day + "T12:00Z").getUTCDay() + 6) % 7) &&
      !p.missing.includes(slot))
  );
}
export function annual(day: string, slot: string, repeat: boolean) {
  return (
    day === slot || (repeat && day.slice(5) === slot.slice(5) && slot < day)
  );
}
