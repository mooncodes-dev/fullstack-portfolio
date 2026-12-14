import { NextResponse } from "next/server";

import { db } from "@/lib/db";
import { normalizePhone } from "@/lib/format";

export const dynamic = "force-dynamic";

type Body = { tenantSlug?: string; phone?: string; code?: string };

export async function POST(request: Request) {
  let body: Body;
  try {
    body = (await request.json()) as Body;
  } catch {
    return NextResponse.json({ ok: false, error: "요청 형식이 올바르지 않습니다." }, { status: 400 });
  }

  const tenantSlug = body.tenantSlug?.trim();
  const phone = normalizePhone(body.phone ?? "");
  const code = body.code?.trim().toUpperCase();

  if (!tenantSlug) return NextResponse.json({ ok: false, error: "매장을 선택해 주세요." }, { status: 400 });
  if (!phone || phone.length < 9) return NextResponse.json({ ok: false, error: "연락처를 정확히 입력해 주세요." }, { status: 400 });

  const tenant = await db.tenant.findUnique({ where: { slug: tenantSlug } });
  if (!tenant) return NextResponse.json({ ok: false, error: "매장을 찾을 수 없습니다." }, { status: 404 });

  const customer = await db.customer.findUnique({ where: { tenantId_phone: { tenantId: tenant.id, phone } } });
  if (!customer) return NextResponse.json({ ok: true, bookings: [], message: "해당 연락처로 등록된 예약이 없습니다." });

  const bookings = await db.booking.findMany({
    where: {
      tenantId: tenant.id,
      customerId: customer.id,
      ...(code ? { code } : {}),
    },
    include: { service: true, staff: true, payment: true },
    orderBy: { startAt: "desc" },
    take: 20,
  });

  const now = Date.now();
  return NextResponse.json({
    ok: true,
    customerName: customer.name,
    bookings: bookings.map((booking) => {
      const hoursUntil = (booking.startAt.getTime() - now) / 3_600_000;
      const manageable = ["PENDING", "CONFIRMED"].includes(booking.status) && hoursUntil > 0;
      return {
        id: booking.id,
        code: booking.code,
        tenantSlug: tenant.slug,
        tenantName: tenant.name,
        serviceId: booking.serviceId,
        serviceName: booking.service.name,
        durationMin: booking.service.durationMin,
        staffId: booking.staffId,
        staffName: booking.staff.name,
        startAt: booking.startAt.toISOString(),
        endAt: booking.endAt.toISOString(),
        status: booking.status,
        price: booking.price,
        depositAmount: booking.depositAmount,
        paymentStatus: booking.paymentStatus,
        paymentMethod: booking.payment?.method ?? null,
        receiptNo: booking.payment?.receiptNo ?? null,
        requestNote: booking.requestNote,
        canCancel: manageable && hoursUntil >= 24,
        canReschedule: manageable && hoursUntil >= 24,
        hoursUntil: Math.round(hoursUntil * 10) / 10,
      };
    }),
  });
}
