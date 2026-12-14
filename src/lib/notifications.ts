import { db } from "@/lib/db";
import { dateKey, formatDateKo, formatTime, kstParts, minutesOfDay, todayKey, weekdayOfKey } from "@/lib/time";

export type TemplateVars = Record<string, string>;

export function renderTemplate(template: string, vars: TemplateVars): string {
  return template.replace(/\{\{\s*([a-zA-Z0-9_]+)\s*\}\}/g, (_, key: string) => vars[key] ?? "");
}

export function templateVars(input: {
  tenantName: string;
  customerName: string;
  serviceName: string;
  staffName: string;
  startAt: Date;
  code: string;
  address?: string;
  phone?: string;
}): TemplateVars {
  return {
    매장명: input.tenantName,
    고객명: input.customerName,
    서비스: input.serviceName,
    담당자: input.staffName,
    날짜: formatDateKo(input.startAt),
    시간: `${formatTime(input.startAt)}`,
    예약번호: input.code,
    주소: input.address ?? "",
    연락처: input.phone ?? "",
    // English aliases keep templates flexible for non-Korean white-label tenants.
    tenant: input.tenantName,
    name: input.customerName,
    service: input.serviceName,
    staff: input.staffName,
    date: formatDateKo(input.startAt),
    time: formatTime(input.startAt),
    code: input.code,
  };
}

export const DEFAULT_TEMPLATES = {
  CONFIRM:
    "[{{매장명}}] {{고객명}}님, 예약이 확정되었습니다.\n• 서비스: {{서비스}}\n• 담당: {{담당자}}\n• 일시: {{날짜}} {{시간}}\n• 예약번호: {{예약번호}}\n방문 10분 전까지 도착 부탁드립니다.",
  D1: "[{{매장명}}] 내일 {{시간}}에 {{서비스}} 예약이 있습니다.\n예약번호 {{예약번호}} · 변경/취소는 예약 조회에서 가능합니다.",
  REMINDER: "[{{매장명}}] {{고객명}}님, {{시간}} 예약이 2시간 남았습니다.\n오시는 길: {{주소}}",
  CARE: "[{{매장명}}] {{고객명}}님, 지난 방문 이후 {{서비스}} 재예약 시기를 안내드려요. 편한 시간에 예약해 주세요.",
} as const;

/** Is the store open at a given instant (store-local hours, breaks, holidays considered)? */
export async function isOpenAt(tenantId: string, at: Date): Promise<{ open: boolean; reason?: string }> {
  const [hours, holiday] = await Promise.all([
    db.businessHour.findFirst({ where: { tenantId, weekday: kstParts(at).weekday } }),
    db.holiday.findFirst({ where: { tenantId, date: dateKey(at) } }),
  ]);
  if (holiday) return { open: false, reason: holiday.reason };
  if (!hours || hours.isClosed) return { open: false, reason: "정기 휴무일" };
  const [openH, openM] = hours.openTime.split(":").map(Number);
  const [closeH, closeM] = hours.closeTime.split(":").map(Number);
  const minutes = minutesOfDay(at);
  if (minutes < openH * 60 + openM || minutes >= closeH * 60 + closeM) {
    return { open: false, reason: `영업시간 ${hours.openTime}–${hours.closeTime} 외` };
  }
  if (hours.breakStart && hours.breakEnd) {
    const [bsH, bsM] = hours.breakStart.split(":").map(Number);
    const [beH, beM] = hours.breakEnd.split(":").map(Number);
    if (minutes >= bsH * 60 + bsM && minutes < beH * 60 + beM) {
      return { open: false, reason: "점심시간" };
    }
  }
  return { open: true };
}

export function maskForLog(phone: string): string {
  const digits = phone.replace(/\D/g, "");
  if (digits.length < 7) return phone;
  return `${digits.slice(0, 3)}-${digits.slice(3, -4).replace(/\d/g, "*")}-${digits.slice(-4)}`;
}

/**
 * Simulated Alimtalk/SMS gateway. A production deployment swaps the body of
 * this function for the vendor API call (e.g. NHN Toast / Solapi) — everything
 * else (templates, rules, logging, retries) stays the same.
 */
async function deliverMock(input: { channel: string; recipient: string; body: string }): Promise<{ status: string; error?: string }> {
  const digits = input.recipient.replace(/\D/g, "");
  if (digits.length < 9) return { status: "FAILED", error: "수신 번호 형식 오류" };
  if (input.body.trim().length === 0) return { status: "FAILED", error: "본문 없음" };
  return { status: "SENT" };
}

export async function sendNotification(input: {
  tenantId: string;
  bookingId?: string;
  customerId?: string;
  channel?: string;
  kind?: string;
  recipient: string;
  template: string;
  vars: TemplateVars;
}): Promise<{ id: string; status: string; body: string }> {
  const body = renderTemplate(input.template, input.vars);
  const result = await deliverMock({ channel: input.channel ?? "ALIMTALK", recipient: input.recipient, body });
  const log = await db.notificationLog.create({
    data: {
      tenantId: input.tenantId,
      bookingId: input.bookingId,
      customerId: input.customerId,
      channel: input.channel ?? "ALIMTALK",
      kind: input.kind ?? "CUSTOM",
      recipient: maskForLog(input.recipient),
      template: input.template,
      body,
      status: result.status,
      error: result.error,
    },
  });
  return { id: log.id, status: log.status, body };
}

/** Sends a booking-related notification using the enabled rule for that kind. */
export async function sendBookingNotification(bookingId: string, kind: "CONFIRM" | "D1" | "REMINDER" | "CARE"): Promise<{ ok: boolean; reason?: string; body?: string }> {
  const booking = await db.booking.findUnique({
    where: { id: bookingId },
    include: { tenant: true, customer: true, service: true, staff: true },
  });
  if (!booking) return { ok: false, reason: "예약을 찾을 수 없습니다." };
  if (booking.status === "CANCELLED" || booking.status === "NO_SHOW") return { ok: false, reason: "취소/노쇼 예약은 발송하지 않습니다." };

  const rule = await db.notificationRule.findFirst({ where: { tenantId: booking.tenantId, kind, enabled: true } });
  const template = rule?.template ?? DEFAULT_TEMPLATES[kind];

  const result = await sendNotification({
    tenantId: booking.tenantId,
    bookingId: booking.id,
    customerId: booking.customerId,
    channel: rule?.channel ?? "ALIMTALK",
    kind,
    recipient: booking.customer.phone,
    template,
    vars: templateVars({
      tenantName: booking.tenant.name,
      customerName: booking.customer.name,
      serviceName: booking.service.name,
      staffName: booking.staff.name,
      startAt: booking.startAt,
      code: booking.code,
      address: booking.tenant.address,
      phone: booking.tenant.phone,
    }),
  });

  await db.booking.update({
    where: { id: booking.id },
    data: kind === "D1" ? { d1Sent: true } : kind === "REMINDER" ? { reminderSent: true } : {},
  });

  return { ok: result.status === "SENT", body: result.body };
}

/**
 * Reminder scheduler. Runs idempotently: D-1 covers bookings starting in the
 * next 24 hours, REMINDER covers bookings inside the rule offset. Safe to call
 * every 10 minutes from a cron or from the store's "지금 실행" button.
 */
export async function runReminderJob(now = new Date()): Promise<{ sent: number; skipped: number; perTenant: { tenantId: string; name: string; sent: number }[] }> {
  const rules = await db.notificationRule.findMany({
    where: { enabled: true, kind: { in: ["D1", "REMINDER"] } },
    include: { tenant: { select: { id: true, name: true } } },
  });

  const perTenant = new Map<string, { tenantId: string; name: string; sent: number }>();
  let sent = 0;
  let skipped = 0;

  for (const rule of rules) {
    const horizonMin = rule.kind === "D1" ? 24 * 60 : Math.max(30, rule.offsetMinutes);
    const until = new Date(now.getTime() + horizonMin * 60_000);
    const candidates = await db.booking.findMany({
      where: {
        tenantId: rule.tenantId,
        status: "CONFIRMED",
        startAt: { gt: now, lte: until },
        ...(rule.kind === "D1" ? { d1Sent: false } : { reminderSent: false }),
      },
      select: { id: true, startAt: true },
      take: 200,
    });

    for (const candidate of candidates) {
      // D-1 should land the evening before, not for a booking later today.
      if (rule.kind === "D1") {
        const hoursAway = (candidate.startAt.getTime() - now.getTime()) / 3_600_000;
        const bookingDay = dateKey(candidate.startAt);
        if (hoursAway < 12 && bookingDay === dateKey(now)) {
          skipped += 1;
          continue;
        }
      }
      const res = await sendBookingNotification(candidate.id, rule.kind as "D1" | "REMINDER");
      if (res.ok) {
        sent += 1;
        const entry = perTenant.get(rule.tenantId) ?? { tenantId: rule.tenantId, name: rule.tenant.name, sent: 0 };
        entry.sent += 1;
        perTenant.set(rule.tenantId, entry);
      } else {
        skipped += 1;
      }
    }
  }

  return { sent, skipped, perTenant: [...perTenant.values()] };
}

export function upcomingWeekdayLabel(date: Date): string {
  const names = ["일", "월", "화", "수", "목", "금", "토"];
  return names[weekdayOfKey(dateKey(date))];
}
