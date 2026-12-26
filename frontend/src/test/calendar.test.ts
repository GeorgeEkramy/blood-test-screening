import { describe, expect, it } from "vitest";
import { reminder } from "../lib/calendar";

describe("the reminder to repeat a blood test", () => {
  it("is one all-day entry the asked number of months ahead", () => {
    const file = reminder("Blood test: Ferritin, B12; folate", 3, new Date(2026, 10, 15, 12));

    expect(file).toContain("DTSTART;VALUE=DATE:20270215\r\n");
    expect(file).toContain("SUMMARY:Blood test: Ferritin\\, B12\\; folate\r\n");
    expect(file.startsWith("BEGIN:VCALENDAR\r\n") && file.endsWith("END:VCALENDAR\r\n")).toBe(true);
  });
});
