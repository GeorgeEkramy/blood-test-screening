/** A calendar file for repeating a blood test. */

const escape = (text: string) => text.replace(/[\\;,]/g, "\\$&").replace(/\r?\n/g, "\\n");
const two = (value: number) => String(value).padStart(2, "0");

/** An iCalendar file (RFC 5545) with one all-day entry, so many months from today. */
export function reminder(title: string, months: number, today = new Date()): string {
  const date = new Date(today.getFullYear(), today.getMonth() + months, today.getDate());
  const now = today.toISOString().replace(/[-:]|\.\d{3}/g, "");
  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Hemoscope//Reminder//EN",
    "BEGIN:VEVENT",
    `UID:${now}@hemoscope`,
    `DTSTAMP:${now}`,
    `DTSTART;VALUE=DATE:${date.getFullYear()}${two(date.getMonth() + 1)}${two(date.getDate())}`,
    `SUMMARY:${escape(title)}`,
    "BEGIN:VALARM",
    "ACTION:DISPLAY",
    `DESCRIPTION:${escape(title)}`,
    "TRIGGER:PT9H",
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
    "",
  ].join("\r\n");
}
