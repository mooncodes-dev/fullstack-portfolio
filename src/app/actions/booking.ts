"use server";

import { revalidatePath } from "next/cache";

import { requireAuth } from "@/lib/auth";
import { cancelBooking, completeBooking, createBooking, markNoShow, rescheduleBooking } from "@/lib/booking-service";
import { db } from "@/lib/db";
import { sendBookingNotification } from "@/lib/notifications";

export type ActionState = { ok: boolean; error?: string; message?: string; code?: string };

function refresh() {
  revalidatePath("/app/dashboard");
  revalidatePath("/app/calendar");
  revalidatePath("/app/bookings");
  revalidatePath("/app/crm");
  revalidatePath("/app/analytics");
  revalidatePath("/app/customers");
}

export async function createBookingAction(input: {
  serviceId: string;
  staffId?: string | null;
  date: string;
  time: string;
  customerName: string;
  customerPhone: string;
  requestNote?: string;
  channel?: string;
  sendConfirmation?: boolean;
}): Promise<ActionState> {
  const ctx = await requireAuth();
  const result = await createBooking({
    tenantId: ctx.tenant.id,
    serviceId: input.serviceId,
    staffId: input.staffId ?? null,
    date: input.date,
    time: input.time,
    customer: { name: input.customerName, phone: input.customerPhone },
    requestNote: input.requestNote,
    channel: input.channel ?? "ADMIN",
    sendConfirmation: input.sendConfirmation ?? false,
    enforceAvailability: false,
  });
  if (!result.ok) return { ok: false, error: result.error };
  refresh();
  return { ok: true, code: result.code, message: "예약이 등록되었습니다." };
}

export async function setBookingStatusAction(bookingId: string, status: "CONFIRMED" | "COMPLETED" | "NO_SHOW" | "CANCELLED"): Promise<ActionState> {
  const ctx = await requireAuth();
  const booking = await db.booking.findFirst({ where: { id: bookingId, tenantId: ctx.tenant.id } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };

  try {
    if (status === "COMPLETED") {
      const result = await completeBooking(bookingId);
      if (!result.ok) return { ok: false, error: result.error };
      refresh();
      return { ok: true, message: "방문 완료로 처리했습니다." };
    }
    if (status === "NO_SHOW") {
      const result = await markNoShow(bookingId);
      if (!result.ok) return { ok: false, error: result.error };
      refresh();
      return { ok: true, message: "노쇼로 처리했습니다." };
    }
    if (status === "CANCELLED") {
      const result = await cancelBooking(bookingId, "매장 취소");
      if (!result.ok) return { ok: false, error: result.error };
      refresh();
      return { ok: true, message: result.refunded ? `예약을 취소하고 ${result.refunded.toLocaleString("ko-KR")}원을 환불했습니다.` : "예약을 취소했습니다." };
    }
    await db.booking.update({ where: { id: bookingId }, data: { status: "CONFIRMED" } });
    refresh();
    return { ok: true, message: "예약을 확정했습니다." };
  } catch (error) {
    console.error("setBookingStatusAction", error);
    return { ok: false, error: "처리 중 오류가 발생했습니다." };
  }
}

export async function rescheduleBookingAction(input: { bookingId: string; date: string; time: string; staffId?: string }): Promise<ActionState> {
  const ctx = await requireAuth();
  const booking = await db.booking.findFirst({ where: { id: input.bookingId, tenantId: ctx.tenant.id } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  const result = await rescheduleBooking(input);
  if (!result.ok) return { ok: false, error: result.error };
  refresh();
  return { ok: true, message: "예약 시간을 변경했습니다." };
}

export async function sendBookingMessageAction(bookingId: string, kind: "CONFIRM" | "D1" | "REMINDER" | "CARE"): Promise<ActionState> {
  const ctx = await requireAuth();
  const booking = await db.booking.findFirst({ where: { id: bookingId, tenantId: ctx.tenant.id } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  const result = await sendBookingNotification(bookingId, kind);
  revalidatePath("/app/messages");
  revalidatePath("/app/bookings");
  if (!result.ok) return { ok: false, error: result.reason ?? "발송에 실패했습니다." };
  return { ok: true, message: "알림톡을 발송했습니다." };
}

export async function updateBookingMemoAction(bookingId: string, memo: string): Promise<ActionState> {
  const ctx = await requireAuth();
  const booking = await db.booking.findFirst({ where: { id: bookingId, tenantId: ctx.tenant.id } });
  if (!booking) return { ok: false, error: "예약을 찾을 수 없습니다." };
  await db.booking.update({ where: { id: bookingId }, data: { internalMemo: memo.slice(0, 500) } });
  refresh();
  return { ok: true, message: "메모를 저장했습니다." };
}

/** Drag-and-drop reschedule from the calendar board. */
export async function moveBookingAction(input: { bookingId: string; date: string; time: string; staffId: string }): Promise<ActionState> {
  return rescheduleBookingAction(input);
}
