import { test, expect } from "vitest";
import { dayPlus, eligible, monday, tags } from "./util";
test("calendar is stable over year and DST boundaries", () => {
  expect(dayPlus("2026-03-29", 1)).toBe("2026-03-30");
  expect(monday("2027-01-03")).toBe("2026-12-28");
});
test("explicit meal overrides an away day", () => {
  const p = { id: "a", away: [0], missing: [] };
  const w = {
    attendance: [
      { day: "2026-12-14", person: "a", slot: "Dinner", present: true },
    ],
  };
  expect(eligible(p, w, "2026-12-14", "Dinner")).toBe(true);
  expect(eligible(p, w, "2026-12-14", "Lunch")).toBe(false);
  expect(tags("  milk, , oats ")).toEqual(["milk", "oats"]);
});
