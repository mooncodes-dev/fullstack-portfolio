import { NextResponse } from "next/server";

import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const ctx = await requireAuth().catch(() => null);
  if (!ctx) return NextResponse.json({ error: "unauthorized" }, { status: 401 });

  const url = new URL(request.url);
  const q = (url.searchParams.get("q") ?? "").trim();
  if (q.length < 1) return NextResponse.json({ customers: [], bookings: [] });
  const digits = q.replace(/\D/g, "");

  const [customers, bookings] = await Promise.all([
    db.customer.findMany({
      where: {
        tenantId: ctx.tenant.id,
        OR: [{ name: { contains: q } }, ...(digits ? [{ phone: { contains: digits } }] : [])],
      },
      select: { id: true, name: true, phone: true, tags: true, lastVisitAt: true },
      orderBy: { lastVisitAt: "desc" },
      take: 6,
    }),
    db.booking.findMany({
      where: {
        tenantId: ctx.tenant.id,
        OR: [{ code: { contains: q.toUpperCase() } }, { customer: { name: { contains: q } } }],
      },
      include: { customer: { select: { name: true } }, service: { select: { name: true } } },
      orderBy: { startAt: "desc" },
      take: 4,
    }),
  ]);

  return NextResponse.json({
    customers: customers.map((customer) => ({
      id: customer.id,
      name: customer.name,
      phone: customer.phone,
      tags: customer.tags,
      lastVisitAt: customer.lastVisitAt?.toISOString() ?? null,
    })),
    bookings: bookings.map((booking) => ({
      id: booking.id,
      code: booking.code,
      customerName: booking.customer.name,
      serviceName: booking.service.name,
      startAt: booking.startAt.toISOString(),
      status: booking.status,
    })),
  });
}
