import { db } from "@/lib/db";
import { addDaysKey, diffDaysKey, hhmm, kstInstant, parseHHMM, todayKey, weekdayOfKey } from "@/lib/time";

export type SlotOption = {
  time: string;
  staffIds: string[];
  capacity: number;
};

export type DayAvailability = {
  date: string;
  weekday: number;
  isClosed: boolean;
  closedReason?: string;
  slots: SlotOption[];
};

export type AvailabilityContext = {
  tenantId: string;
  slotInterval: number;
  leadTimeMinutes: number;
  windowDays: number;
  durationMin: number;
  bufferMin: number;
  staff: { id: string; name: string; color: string }[];
  businessHours: Map<number, { open: number; close: number; breakStart: number | null; breakEnd: number | null; closed: boolean }>;
  staffHours: Map<string, Map<number, { start: number; end: number; off: boolean }>>;
  holidays: Map<string, string>;
  busy: Map<string, { start: number; end: number }[]>;
  now: Date;
};

type BusyRow = { staffId: string; startAt: Date; endAt: Date };

/**
 * Loads everything the slot engine needs in a handful of queries so a whole
 * month of availability costs the same as a single day.
 */
export async function loadAvailabilityContext(input: {
  tenantId: string;
  serviceId: string;
  staffId?: string | null;
  rangeStart?: string;
  rangeEnd?: string;
  now?: Date;
}): Promise<AvailabilityContext | null> {
  const tenant = await db.tenant.findUnique({ where: { id: input.tenantId } });
  if (!tenant) return null;
  const service = await db.service.findFirst({
    where: { id: input.serviceId, tenantId: tenant.id, isActive: true },
  });
  if (!service) return null;

  const rangeStart = input.rangeStart ?? todayKey();
  const rangeEnd = input.rangeEnd ?? addDaysKey(rangeStart, tenant.bookingWindowDays);

  const staffWhere = input.staffId
    ? { tenantId: tenant.id, isActive: true, id: input.staffId, services: { some: { serviceId: service.id } } }
    : { tenantId: tenant.id, isActive: true, services: { some: { serviceId: service.id } } };

  const staff = await db.staff.findMany({
    where: staffWhere,
    select: { id: true, name: true, color: true, staffHours: true },
    orderBy: [{ sortOrder: "asc" }, { createdAt: "asc" }],
  });

  const [businessHours, holidays, busyRows] = await Promise.all([
    db.businessHour.findMany({ where: { tenantId: tenant.id } }),
    db.holiday.findMany({
      where: { tenantId: tenant.id, date: { gte: rangeStart, lte: rangeEnd } },
    }),
    db.booking.findMany({
      where: {
        tenantId: tenant.id,
        staffId: { in: staff.map((member) => member.id) },
        status: { in: ["PENDING", "CONFIRMED", "COMPLETED"] },
        startAt: {
          gte: kstInstant(addDaysKey(rangeStart, -1)),
          lte: kstInstant(addDaysKey(rangeEnd, 1)),
        },
      },
      select: { staffId: true, startAt: true, endAt: true },
    }),
  ]);

  if (staff.length === 0) return null;

  const businessMap = new Map<number, { open: number; close: number; breakStart: number | null; breakEnd: number | null; closed: boolean }>();
  for (let d = 0; d < 7; d += 1) {
    const row = businessHours.find((h) => h.weekday === d);
    businessMap.set(d, {
      open: parseHHMM(row?.openTime ?? "10:00"),
      close: parseHHMM(row?.closeTime ?? "19:00"),
      breakStart: row?.breakStart ? parseHHMM(row.breakStart) : null,
      breakEnd: row?.breakEnd ? parseHHMM(row.breakEnd) : null,
      closed: row?.isClosed ?? d === 0,
    });
  }

  const staffHourMap = new Map<string, Map<number, { start: number; end: number; off: boolean }>>();
  for (const s of staff) {
    const perDay = new Map<number, { start: number; end: number; off: boolean }>();
    for (const h of s.staffHours) {
      perDay.set(h.weekday, { start: parseHHMM(h.startTime), end: parseHHMM(h.endTime), off: h.isOff });
    }
    staffHourMap.set(s.id, perDay);
  }

  const busy = new Map<string, { start: number; end: number }[]>();
  const pushBusy = (key: string, start: number, end: number) => {
    const list = busy.get(key) ?? [];
    list.push({ start, end });
    busy.set(key, list);
  };
  for (const row of busyRows as BusyRow[]) {
    const shiftedStart = new Date(row.startAt.getTime() + 9 * 60 * 60_000);
    const key = `${shiftedStart.getUTCFullYear()}-${String(shiftedStart.getUTCMonth() + 1).padStart(2, "0")}-${String(shiftedStart.getUTCDate()).padStart(2, "0")}`;
    const startMin = shiftedStart.getUTCHours() * 60 + shiftedStart.getUTCMinutes();
    const endMin = startMin + Math.round((row.endAt.getTime() - row.startAt.getTime()) / 60_000);
    pushBusy(`${key}:${row.staffId}`, startMin, endMin + service.bufferMin);
  }

  return {
    tenantId: tenant.id,
    slotInterval: tenant.slotIntervalMin,
    leadTimeMinutes: tenant.leadTimeHours * 60,
    windowDays: tenant.bookingWindowDays,
    durationMin: service.durationMin,
    bufferMin: service.bufferMin,
    staff: staff.map((s) => ({ id: s.id, name: s.name, color: s.color })),
    businessHours: businessMap,
    staffHours: staffHourMap,
    holidays: new Map(holidays.map((h) => [h.date, h.reason])),
    busy,
    now: input.now ?? new Date(),
  };
}

function localMinutesOfNow(date: Date): number {
  const shifted = new Date(date.getTime() + 9 * 60 * 60_000);
  return shifted.getUTCHours() * 60 + shifted.getUTCMinutes();
}

function overlaps(aStart: number, aEnd: number, bStart: number, bEnd: number): boolean {
  return aStart < bEnd && bStart < aEnd;
}

export function slotsForDate(ctx: AvailabilityContext, date: string): DayAvailability {
  const weekday = weekdayOfKey(date);
  const hours = ctx.businessHours.get(weekday);
  const base: DayAvailability = { date, weekday, isClosed: false, slots: [] };

  const holidayReason = ctx.holidays.get(date);
  if (holidayReason) return { ...base, isClosed: true, closedReason: holidayReason };
  if (!hours || hours.closed) return { ...base, isClosed: true, closedReason: "정기 휴무일" };

  const daysAhead = diffDaysKey(date, todayKey());
  if (daysAhead < 0) return { ...base, isClosed: true, closedReason: "지난 날짜" };
  if (daysAhead > ctx.windowDays) return { ...base, isClosed: true, closedReason: "예약 가능 기간 초과" };

  const nowMinutes = localMinutesOfNow(ctx.now);
  const earliest = daysAhead === 0 ? nowMinutes + ctx.leadTimeMinutes : -1;

  const slotMap = new Map<string, string[]>();

  for (const member of ctx.staff) {
    const shift = ctx.staffHours.get(member.id)?.get(weekday);
    if (!shift || shift.off) continue;
    const shiftStart = Math.max(shift.start, hours.open);
    const shiftEnd = Math.min(shift.end, hours.close);
    if (shiftEnd - shiftStart < ctx.durationMin) continue;

    let cursor = Math.ceil(shiftStart / ctx.slotInterval) * ctx.slotInterval;
    while (cursor + ctx.durationMin <= shiftEnd) {
      if (cursor < earliest) {
        cursor += ctx.slotInterval;
        continue;
      }
      let blocked = false;
      if (hours.breakStart !== null && hours.breakEnd !== null) {
        if (overlaps(cursor, cursor + ctx.durationMin, hours.breakStart, hours.breakEnd)) blocked = true;
      }
      if (!blocked) {
        const busy = ctx.busy.get(`${date}:${member.id}`) ?? [];
        for (const b of busy) {
          if (overlaps(cursor, cursor + ctx.durationMin + ctx.bufferMin, b.start, b.end)) {
            blocked = true;
            break;
          }
        }
      }
      if (!blocked) {
        const label = hhmm(cursor);
        const list = slotMap.get(label) ?? [];
        list.push(member.id);
        slotMap.set(label, list);
      }
      cursor += ctx.slotInterval;
    }
  }

  const slots: SlotOption[] = [...slotMap.entries()]
    .map(([time, staffIds]) => ({ time, staffIds, capacity: staffIds.length }))
    .sort((a, b) => a.time.localeCompare(b.time));

  return { ...base, slots };
}

export async function getDayAvailability(input: {
  tenantId: string;
  serviceId: string;
  staffId?: string | null;
  date: string;
}): Promise<DayAvailability> {
  const ctx = await loadAvailabilityContext({
    tenantId: input.tenantId,
    serviceId: input.serviceId,
    staffId: input.staffId,
    rangeStart: input.date,
    rangeEnd: input.date,
  });
  if (!ctx) return { date: input.date, weekday: weekdayOfKey(input.date), isClosed: true, closedReason: "예약 불가", slots: [] };
  return slotsForDate(ctx, input.date);
}

/** Month of day summaries for the portal calendar. */
export async function getAvailabilityForRange(input: {
  tenantId: string;
  serviceId: string;
  staffId?: string | null;
  startDate: string;
  days: number;
}): Promise<DayAvailability[]> {
  const endDate = addDaysKey(input.startDate, input.days - 1);
  const ctx = await loadAvailabilityContext({
    tenantId: input.tenantId,
    serviceId: input.serviceId,
    staffId: input.staffId,
    rangeStart: input.startDate,
    rangeEnd: endDate,
  });
  if (!ctx) return [];
  return Array.from({ length: input.days }, (_, i) => slotsForDate(ctx, addDaysKey(input.startDate, i)));
}

/** First date (within the window) that has an open slot, used by the assistant. */
export async function findNextOpenDay(input: {
  tenantId: string;
  serviceId: string;
  staffId?: string | null;
  fromDate?: string;
  withinDays?: number;
}): Promise<{ date: string; slots: SlotOption[] } | null> {
  const start = input.fromDate ?? todayKey();
  const span = input.withinDays ?? 14;
  const days = await getAvailabilityForRange({
    tenantId: input.tenantId,
    serviceId: input.serviceId,
    staffId: input.staffId,
    startDate: start,
    days: span,
  });
  const found = days.find((d) => d.slots.length > 0);
  return found ? { date: found.date, slots: found.slots } : null;
}
