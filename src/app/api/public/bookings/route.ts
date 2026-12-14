import { NextResponse } from "next/server";

import { createBooking } from "@/lib/booking-service";
import { db } from "@/lib/db";

export const dynamic = "force-dynamic";

type Body = {
  tenantSlug?: string;
  serviceId?: string;
  staffId?: string | null;
  date?: string;
  time?: string;
  customer?: {	name?: string; phone?: string; email?: string; memo?: string };
  requestNote?: string;
  answers?: { question: string; answer: string }[];
  payment?: {
    method?: "CARD" | "KAKAO_PAY" | "NAVER_PAY" | "TRANSFER";
    cardNumber?: string;
    expiry?: string;
    cvc?: string;
    holder?: string;
  } | null;
  channel?: string;
};

export async function POST(request: Request) {
  let body: Body;
  try {
    body = (await request.json()) as Body;
  } catch {
    return NextResponse.json({ ok: false, error: "요청 형식이 올바르지 않습니다." }, { status: 400 });
  }

  const tenantSlug = body.tenantSlug?.trim();
  if (!tenantSlug || !body.serviceId || !body.date || !body.time) {
    return NextResponse.json({ ok: false, error: "필수 정보가 부족합니다." }, { status: 400 });
  }
  const tenant = await db.tenant.findUnique({ where: { slug: tenantSlug } });
  if (!tenant) return NextResponse.json({ ok: false, error: "매장을 찾을 수 없습니다." }, { status: 404 });

  const result = await createBooking({
    tenantId: tenant.id,
    serviceId: body.serviceId,
    staffId: body.staffId ?? null,
    date: body.date,
    time: body.time,
    customer: {
      name: body.customer?.name ?? "",
      phone: body.customer?.phone ?? "",
      email: body.customer?.email,
      memo: body.customer?.memo,
    },
    requestNote: body.requestNote,
    answers: body.answers,
    channel: body.channel === "WIDGET" ? "WIDGET" : "PORTAL",
    payment: body.payment
      ? {
          method: body.payment.method ?? "CARD",
          cardNumber: body.payment.cardNumber,
          expiry: body.payment.expiry,
          cvc: body.payment.cvc,
          holder: body.payment.holder,
        }
      : null,
    sendConfirmation: true,
    enforceAvailability: true,
    source: "PORTAL",
  });

  if (!result.ok) return NextResponse.json({ ok: false, error: result.error }, { status: 400 });

  return NextResponse.json({
    ok: true,
    code: result.code,
    staffId: result.staffId,
    startAt: result.startAt.toISOString(),
    endAt: result.endAt.toISOString(),
    receipt: result.paymentReceipt ?? null,
    deposit: tenant.depositEnabled ? tenant.depositAmount : 0,
  });
}
