import { NextResponse } from "next/server";

import { cancelBooking, rescheduleBooking } from "@/lib/booking-service";
import { db } from "@/lib/db";
import { normalizePhone } from "@/lib/format";
import { formatDateKo, formatTime } from "@/lib/time";

export const dynamic = "force-dynamic";

type Body = {
  action?: "cancel" | "reschedule";
  tenantSlug?: string;
  code?: string;
  phone?: string;
  date?: string;
  time?: string;
  staffId?: string;
};

export async function POST(request: Request) {
  let body: Body;
  try {
    body = (await request.json()) as Body;
  } catch {
    return NextResponse.json({ ok: false, error: "요청 형식이 올바르지 않습니다." }, { status: 400 });
  }

  const tenantSlug = body.tenantSlug?.trim();
  const code = body.code?.trim().toUpperCase();
  const phone = normalizePhone(body.phone ?? "");
  if (!tenantSlug || !code || !phone) {
    return NextResponse.json({ ok: false, error: "예약번호와 연락처를 확인해 주세요." }, { status: 400 });
  }

  const tenant = await db.tenant.findUnique({ where: { slug: tenantSlug } });
  if (!tenant) return NextResponse.json({ ok: false, error: "매장을 찾을 수 없습니다." }, { status: 404 });

  const booking = await db.booking.findUnique({
    where: { code },
    include: { customer: true, service: true },
  });
  if (!booking || booking.tenantId !== tenant.id || normalizePhone(booking.customer.phone) !== phone) {
    return NextResponse.json({ ok: false, error: "예약을 확인할 수 없습니다. 예약번호와 연락처를 다시 확인해 주세요." }, { status: 404 });
  }

  const hoursUntil = (booking.startAt.getTime() - Date.now()) / 3_600_000;
  if (hoursUntil < 24) {
    return NextResponse.json(
      { ok: false, error: "방문 24시간 이내에는 온라인 변경·취소가 어렵습니다. 매장으로 연락해 주세요." },
      { status: 400 },
    );
  }
  if (!["PENDING", "CONFIRMED"].includes(booking.status)) {
    return NextResponse.json({ ok: false, error: "이미 완료되었거나 취소된 예약입니다." }, { status: 400 });
  }

  if (body.action === "cancel") {
    const result = await cancelBooking(booking.id, "고객 요청 (온라인)");
    if (!result.ok) return NextResponse.json({ ok: false, error: result.error }, { status: 400 });
    return NextResponse.json({
      ok: true,
      message: result.refunded
        ? `예약을 취소했습니다. 예약금 ${result.refunded.toLocaleString("ko-KR")}원은 3~5영업일 내 환불됩니다.`
        : "예약을 취소했습니다.",
      refunded: result.refunded ?? 0,
    });
  }

  if (body.action === "reschedule") {
    if (!body.date || !body.time) return NextResponse.json({ ok: false, error: "변경할 날짜와 시간을 선택해 주세요." }, { status: 400 });
    const result = await rescheduleBooking({
      bookingId: booking.id,
      date: body.date,
      time: body.time,
      staffId: body.staffId,
    });
    if (!result.ok) return NextResponse.json({ ok: false, error: result.error }, { status: 400 });
    return NextResponse.json({
      ok: true,
      message: `예약을 ${formatDateKo(body.date)} ${formatTime(new Date(body.date + "T" + body.time + ":00+09:00"))}로 변경했습니다.`,
    });
  }

  return NextResponse.json({ ok: false, error: "지원하지 않는 작업입니다." }, { status: 400 });
}
