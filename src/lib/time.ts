/**
 * Time helpers.
 *
 * Every store operates in Asia/Seoul (UTC+9, no daylight saving), so the whole
 * product reasons about "store local time" deterministically: a date key
 * (YYYY-MM-DD) plus minutes-of-day is converted to a UTC instant for storage.
 * Moving to another timezone later only requires changing KST_OFFSET_MIN and
 * the tenant.timezone default.
 */

export const KST_OFFSET_MIN = 9 * 60;
const DAY_MS = 24 * 60 * 60 * 1000;

export type DateParts = {
  year: number;
  month: number; // 1-12
  day: number;
  weekday: number; // 0 = Sunday ... 6 = Saturday
  hour: number;
  minute: number;
};

/** Break a UTC instant down into store-local parts. */
export function kstParts(date: Date): DateParts {
  const shifted = new Date(date.getTime() + KST_OFFSET_MIN * 60_000);
  return {
    year: shifted.getUTCFullYear(),
    month: shifted.getUTCMonth() + 1,
    day: shifted.getUTCDate(),
    weekday: shifted.getUTCDay(),
    hour: shifted.getUTCHours(),
    minute: shifted.getUTCMinutes(),
  };
}

export function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

/** "YYYY-MM-DD" for the store-local day of a UTC instant. */
export function dateKey(date: Date = new Date()): string {
  const p = kstParts(date);
  return `${p.year}-${pad2(p.month)}-${pad2(p.day)}`;
}

export function parseDateKey(key: string): { year: number; month: number; day: number } {
  const [year, month, day] = key.split("-").map((n) => Number(n));
  return { year, month, day };
}

/** The UTC instant for a store-local date and "HH:mm". */
export function kstInstant(key: string, time = "00:00"): Date {
  const { year, month, day } = parseDateKey(key);
  const [hour, minute] = time.split(":").map((n) => Number(n));
  return new Date(Date.UTC(year, month - 1, day, hour, minute) - KST_OFFSET_MIN * 60_000);
}

export function addDaysKey(key: string, days: number): string {
  const { year, month, day } = parseDateKey(key);
  const d = new Date(Date.UTC(year, month - 1, day) + days * DAY_MS);
  return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}`;
}

export function weekdayOfKey(key: string): number {
  const { year, month, day } = parseDateKey(key);
  return new Date(Date.UTC(year, month - 1, day)).getUTCDay();
}

export function todayKey(): string {
  return dateKey(new Date());
}

export function minutesOfDay(instant: Date): number {
  const p = kstParts(instant);
  return p.hour * 60 + p.minute;
}

export function hhmm(minutes: number): string {
  const m = ((minutes % 1440) + 1440) % 1440;
  return `${pad2(Math.floor(m / 60))}:${pad2(m % 60)}`;
}

export function parseHHMM(time: string): number {
  const [h, m] = time.split(":").map((n) => Number(n));
  return h * 60 + (m || 0);
}

const WEEKDAY_KO = ["일", "월", "화", "수", "목", "금", "토"];
const WEEKDAY_FULL_KO = ["일요일", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일"];

export function weekdayKo(weekday: number): string {
  return WEEKDAY_KO[((weekday % 7) + 7) % 7];
}

export function weekdayFullKo(weekday: number): string {
  return WEEKDAY_FULL_KO[((weekday % 7) + 7) % 7];
}

/** "12월 14일 (일)" */
export function formatDateKo(input: Date | string): string {
  const p = typeof input === "string" ? partsFromKey(input) : kstParts(input);
  return `${p.month}월 ${p.day}일 (${weekdayKo(p.weekday)})`;
}

function partsFromKey(key: string): DateParts {
  const { year, month, day } = parseDateKey(key);
  const weekday = weekdayOfKey(key);
  return { year, month, day, weekday, hour: 0, minute: 0 };
}

/** "2026. 12. 14" */
export function formatDateDot(input: Date | string): string {
  const p = typeof input === "string" ? partsFromKey(input) : kstParts(input);
  return `${p.year}. ${pad2(p.month)}. ${pad2(p.day)}`;
}

/** "2026년 12월 14일 (일)" */
export function formatDateLongKo(input: Date | string): string {
  const p = typeof input === "string" ? partsFromKey(input) : kstParts(input);
  return `${p.year}년 ${p.month}월 ${p.day}일 (${weekdayKo(p.weekday)})`;
}

/** "15:30" store-local clock time. */
export function formatTime(date: Date): string {
  const p = kstParts(date);
  return `${pad2(p.hour)}:${pad2(p.minute)}`;
}

/** "오후 3:30" */
export function formatTimeKo(date: Date): string {
  const p = kstParts(date);
  const meridiem = p.hour < 12 ? "오전" : "오후";
  const h12 = p.hour % 12 === 0 ? 12 : p.hour % 12;
  return `${meridiem} ${h12}:${pad2(p.minute)}`;
}

export function formatRangeKo(start: Date, end: Date): string {
  return `${formatTimeKo(start)} – ${formatTimeKo(end)}`;
}

export function formatMonthKo(year: number, month: number): string {
  return `${year}년 ${month}월`;
}

/** Sunday-first start of week for a date key. */
export function startOfWeekKey(key: string): string {
  return addDaysKey(key, -weekdayOfKey(key));
}

export function weekKeys(key: string): string[] {
  const start = startOfWeekKey(key);
  return Array.from({ length: 7 }, (_, i) => addDaysKey(start, i));
}

export function monthKeys(year: number, month: number): string[] {
  const length = new Date(Date.UTC(year, month, 0)).getUTCDate();
  return Array.from({ length }, (_, i) => `${year}-${pad2(month)}-${pad2(i + 1)}`);
}

export function addMonths(year: number, month: number, delta: number): { year: number; month: number } {
  const zero = year * 12 + (month - 1) + delta;
  return { year: Math.floor(zero / 12), month: (zero % 12) + 1 };
}

export function minutesBetween(a: Date, b: Date): number {
  return Math.round((b.getTime() - a.getTime()) / 60_000);
}

/** Difference in whole days between two date keys (a - b). */
export function diffDaysKey(a: string, b: string): number {
  const pa = parseDateKey(a);
  const pb = parseDateKey(b);
  const ta = Date.UTC(pa.year, pa.month - 1, pa.day);
  const tb = Date.UTC(pb.year, pb.month - 1, pb.day);
  return Math.round((ta - tb) / DAY_MS);
}

export function isPast(date: Date): boolean {
  return date.getTime() < Date.now();
}

export function relativeDayKo(key: string): string {
  const diff = diffDaysKey(key, todayKey());
  if (diff === 0) return "오늘";
  if (diff === 1) return "내일";
  if (diff === -1) return "어제";
  if (diff > 1 && diff < 7) return `${diff}일 후`;
  if (diff < -1 && diff > -7) return `${Math.abs(diff)}일 전`;
  return formatDateKo(key);
}

export function isoWeekdayLabel(key: string): string {
  return weekdayKo(weekdayOfKey(key));
}
