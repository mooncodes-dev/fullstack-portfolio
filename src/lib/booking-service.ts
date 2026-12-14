import { randomInt } from "node:crypto";

import { loadAvailabilityContext, slotsForDate } from "@/lib/availability";
import { db } from "@/lib/db";
import { normalizePhone } from "@/lib/format";
import { processMockPayment, receiptNumber } from "@/lib/payments";
import { sendBookingNotification } from "@/lib/notifications";
import { kstInstant, parseHHMM, todayKey } from "@/lib/time";

export type CreateBookingInput = {
  tenantId: string;
  serviceId: string;
  staffId?: string | null;
  date: string;
  time: string;
  customer: { name: string; phone: string; email?: string; memo?: string };
  requestNote?: string;
  answers?: { question: string; answer: string }[];
  channel?: string;
  payment?: {
    method: "CARD" | "KAKAO_PAY" | "NAVER_PAY" | "TRANSFER";
    cardNumber?: string;
    expiry?: string;
    cvc?: string;
    holder?: string;
  } | null;
  sendConfirmation?: boolean;
  enforceAvailability?: boolean;
  status?: "PENDING" | "CONFIRMED";
  source?: string;
};

export type CreateBookingResult =
  | { ok: true; bookingId: string; code: string; paymentReceipt?: string; staffId: string; startAt: Date; endAt: Date }
  | { ok: false; error: string };

function bookingCode(): string {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let code = "";
  for (let i = 0; i < 6; i += 1) code += alphabet[randomInt(0, alphabet.length)];
  return `RF-${code}`;
}

export async function createBooking(input: CreateBookingInput): Promise<CreateBookingResult> {
  const tenant = await db.tenant.findUnique({ where: { id: input.tenantId } });
  if (!tenant) return { ok: false, error: "매장을 찾을 수 없습니다." };

  const service = await db.service.findFirst({
    where: { id: input.serviceId, tenantId: tenant.id, isActive: true },
  });
  if (!service) return { ok: false, error: "선택한 서비스를 찾을 수 없습니다." };

  const name = input.customer.name.trim();
  const phone = normalizePhone(input.customer.phone);
  if (name.length < 2) return { ok: false, error: "이름을 2자 이상 입력해 주세요." };
  if (phone.length < 9) return { ok: false, error: "연락처를 정확히 입력해 주세요." };

  if (!/^\d{4}-\d{2}-\d{2}$/.test(input.date) || !/^\d{2}:\d{2}$/.test(input.time)) {
    return { ok: false, error: "날짜와 시간을 선택해 주세요." };
  }
  const startMinutes = parseHHMM(input.time);
  if (startMinutes < 0 || startMinutes > 24 * 60) return { ok: false, error: "시간을 확인해 주세요." };
  if (input.date < todayKey()) return { ok: false, error: "지난 날짜에는 예약할 수 없습니다." };

  const startAt = kstInstant(input.date, input.time);
  const endAt = new Date(startAt.getTime() + service.durationMin * 60_000);

  let staffId = input.staffId ?? null;
  if (staffId) {
    const mapping = await db.staffService.findFirst({ where: { staffId, serviceId: service.id } });
    const staff = await db.staff.findFirst({ where: { id: staffId, tenantId: tenant.id, isActive: true } });
    if (!staff || !mapping) {
      staffId = null;
    }
  }

  if (input.enforceAvailability !== false) {
    const ctx = await loadAvailabilityContext({
      tenantId: tenant.id,
      serviceId: service.id,
      staffId,
      rangeStart: input.date,
      rangeEnd: input.date,
    });
    if (!ctx) return { ok: false, error: "예약 가능한 담당자가 없습니다." };
    const day = slotsForDate(ctx, input.date);
    const slot = day.slots.find((s) => s.time === input.time);
    if (!slot) return { ok: false, error: "선택한 시간에는 예약이 어렵습니다. 다른 시간을 선택해 주세요." };
    if (!staffId) staffId = slot.staffIds[0] ?? null;
    if (!staffId) return { ok: false, error: "예약 가능한 담당자가 없습니다." };
  } else {
    // Manual store registration: only prevent double-booking the same staff.
    if (!staffId) {
      const candidate = await db.staff.findFirst({
        where: { tenantId: tenant.id, isActive: true, services: { some: { serviceId: service.id } } },
        orderBy: { sortOrder: "asc" },
      });
      if (!candidate) return { ok: false, error: "담당자를 지정해 주세요." };
      staffId = candidate.id;
    }
    const conflict = await db.booking.findFirst({
      where: {
        tenantId: tenant.id,
        staffId,
        status: { in: ["PENDING", "CONFIRMED", "COMPLETED"] },
        startAt: { lt: endAt },
        endAt: { gt: startAt },
      },
    });
    if (conflict) return { ok: false, error: "해당 담당자에게 겹치는 예약이 있습니다." };
  }

  const customer = await db.customer.upsert({
    where: { tenantId_phone: { tenantId: tenant.id, phone } },
    create: {
      tenantId: tenant.id,
      name,
      phone,
      email: input.customer.email?.trim() || null,
      memo: input.customer.memo ?? null,
      source: input.source ?? input.channel ?? "PORTAL",
    },
    update: {
      name,
      ...(input.customer.email ? { email: input.customer.email.trim() } : {}),
      ...(input.customer.memo ? { memo: input.customer.memo } : {}),
    },
  });

  // Store-side registrations (phone / walk-in / admin) never ask for a deposit.
  const staffChannel = ["ADMIN", "PHONE", "WALK_IN"].includes(input.channel ?? "");
  const depositAmount = !staffChannel && service.depositRequired && tenant.depositEnabled ? tenant.depositAmount : 0;
  let paymentInfo: { receipt: string; last4: string } | null = null;

  if (depositAmount > 0) {
    if (!input.payment) return { ok: false, error: "예약금 결제가 필요합니다." };
    const result = processMockPayment({ ...input.payment, amount: depositAmount });
    if (!result.ok) return { ok: false, error: result.error };
    paymentInfo = { receipt: result.receiptNo, last4: result.last4 };
  }

  let code = bookingCode();
  for (let attempt = 0; attempt < 5; attempt += 1) {
    const exists = await db.booking.findUnique({ where: { code } });
    if (!exists) break;
    code = bookingCode();
  }

  const booking = await db.booking.create({
    data: {
      tenantId: tenant.id,
      code,
      customerId: customer.id,
      serviceId: service.id,
      staffId,
      startAt,
      endAt,
      status: input.status ?? (depositAmount > 0 && !paymentInfo ? "PENDING" : "CONFIRMED"),
      channel: input.channel ?? "PORTAL",
      price: service.price,
      depositAmount,
      paymentStatus: paymentInfo ? "PAID" : "NONE",
      requestNote: input.requestNote?.trim() || null,
      answers: input.answers?.length ? JSON.stringify(input.answers) : null,
      payment: paymentInfo
        ? {
            create: {
              tenantId: tenant.id,
              customerId: customer.id,
              amount: depositAmount,
              method: input.payment?.method ?? "CARD",
              status: "PAID",
              provider: "MOCK",
              receiptNo: paymentInfo.receipt,
              cardLast4: paymentInfo.last4,
            },
          }
        : undefined,
    },
  });

  // Keep the CRM in step with the reservation book.
  const openLead = await db.lead.findFirst({
    where: { tenantId: tenant.id, customerId: customer.id, stage: { in: ["NEW", "CONFIRMED"] } },
  });
  if (openLead) {
    await db.lead.update({
      where: { id: openLead.id },
      data: {
        stage: "CONFIRMED",
        value: service.price,
        nextActionAt: startAt,
        lastContactAt: new Date(),
        activities: { create: { type: "STAGE", body: `예약 확정 (${input.date} ${input.time} · ${service.name})`, actor: "예약 시스템" } },
      },
    });
  }

  if (input.sendConfirmation) {
    await sendBookingNotification(booking.id, "CONFIRM");
  }

  return {
    ok: true,
    bookingId: booking.id,
    code: booking.code,
    paymentReceipt: paymentInfo?.receipt,
    staffId,
    startAt,
    endAt,
  };
}

/** Called when a booking is marked completed — keeps 360° customer stats truthful. */
export async function completeBooking(bookingId: string): Promise<{ ok: boolean; error?: string }> {
  const booking = await db.booking.findUnique({ where: { id: bookingId }, include: { customer: true } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  if (booking.status === "COMPLETED") return { ok: true };
  if (booking.status === "CANCELLED") return { ok: false, error: "취소된 예약은 완료 처리할 수 없습니다." };

  await db.booking.update({ where: { id: booking.id }, data: { status: "COMPLETED" } });
  await db.customer.update({
    where: { id: booking.customerId },
    data: {
      visitCount: { increment: 1 },
      totalSpent: { increment: booking.price },
      lastVisitAt: booking.startAt,
      tags: booking.customer.visitCount + 1 >= 5 ? ensureTag(booking.customer.tags, "단골") : booking.customer.tags,
    },
  });

  const lead = await db.lead.findFirst({ where: { tenantId: booking.tenantId, customerId: booking.customerId } });
  if (lead) {
    await db.lead.update({
      where: { id: lead.id },
      data: {
        stage: "VISITED",
        value: booking.price,
        lastContactAt: new Date(),
        nextActionAt: new Date(booking.startAt.getTime() + 28 * 86400_000),
        activities: { create: { type: "PAYMENT", body: `방문 완료 · ${booking.price.toLocaleString("ko-KR")}원 결제`, actor: "예약 시스템" } },
      },
    });
  }

  return { ok: true };
}

export function ensureTag(tags: string, tag: string): string {
  const list = tags.split(",").map((t) => t.trim()).filter(Boolean);
  if (!list.includes(tag)) list.push(tag);
  return list.join(",");
}

export async function markNoShow(bookingId: string): Promise<{ ok: boolean; error?: string }> {
  const booking = await db.booking.findUnique({ where: { id: bookingId } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  if (booking.status === "NO_SHOW") return { ok: true };

  await db.booking.update({ where: { id: booking.id }, data: { status: "NO_SHOW" } });
  await db.customer.update({ where: { id: booking.customerId }, data: { noShowCount: { increment: 1 } } });
  const lead = await db.lead.findFirst({ where: { tenantId: booking.tenantId, customerId: booking.customerId } });
  if (lead) {
    await db.lead.update({
      where: { id: lead.id },
      data: {
        stage: "CHURNED",
        activities: { create: { type: "STAGE", body: "노쇼 처리 — 재접촉 필요", actor: "매장" } },
      },
    });
  }
  return { ok: true };
}

export async function cancelBooking(bookingId: string, reason?: string): Promise<{ ok: boolean; error?: string; refunded?: number }> {
  const booking = await db.booking.findUnique({ where: { id: bookingId }, include: { payment: true } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  if (booking.status === "CANCELLED") return { ok: true };

  await db.booking.update({
    where: { id: booking.id },
    data: { status: "CANCELLED", cancelledAt: new Date(), cancelReason: reason ?? "고객 요청" },
  });

  let refunded = 0;
  if (booking.payment && booking.payment.status === "PAID" && booking.payment.amount > 0) {
    await db.payment.update({ where: { id: booking.payment.id }, data: { status: "REFUNDED", refundedAt: new Date() } });
    await db.booking.update({ where: { id: booking.id }, data: { paymentStatus: "REFUNDED" } });
    refunded = booking.payment.amount;
  }

  const lead = await db.lead.findFirst({ where: { tenantId: booking.tenantId, customerId: booking.customerId } });
  if (lead && lead.stage !== "VISITED") {
    await db.lead.update({
      where: { id: lead.id },
      data: { stage: "CHURNED", activities: { create: { type: "STAGE", body: `예약 취소 — ${reason ?? "고객 요청"}`, actor: "매장" } } },
    });
  }

  return { ok: true, refunded };
}

export async function rescheduleBooking(input: {
  bookingId: string;
  date: string;
  time: string;
  staffId?: string;
}): Promise<{ ok: boolean; error?: string }> {
  const booking = await db.booking.findUnique({ where: { id: input.bookingId }, include: { service: true } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  if (booking.status === "CANCELLED" || booking.status === "NO_SHOW") {
    return { ok: false, error: "취소·노쇼 예약은 변경할 수 없습니다." };
  }

  const startAt = kstInstant(input.date, input.time);
  const endAt = new Date(startAt.getTime() + booking.service.durationMin * 60_000);
  const staffId = input.staffId ?? booking.staffId;

  const conflict = await db.booking.findFirst({
    where: {
      tenantId: booking.tenantId,
      staffId,
      id: { not: booking.id },
      status: { in: ["PENDING", "CONFIRMED", "COMPLETED"] },
      startAt: { lt: endAt },
      endAt: { gt: startAt },
    },
  });
  if (conflict) return { ok: false, error: "해당 시간에 다른 예약이 있습니다." };

  await db.booking.update({
    where: { id: booking.id },
    data: { startAt, endAt, staffId, reminderSent: false, d1Sent: false },
  });

  const lead = await db.lead.findFirst({ where: { tenantId: booking.tenantId, customerId: booking.customerId } });
  if (lead) {
    await db.lead.update({
      where: { id: lead.id },
      data: { nextActionAt: startAt, activities: { create: { type: "NOTE", body: `예약 시간 변경 → ${input.date} ${input.time}`, actor: "매장" } } },
    });
  }
  return { ok: true };
}

export function receiptFallback(prefix: string): string {
  return receiptNumber(prefix);
}
