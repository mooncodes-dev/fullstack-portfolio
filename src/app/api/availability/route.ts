import { NextResponse } from "next/server";

import { getAvailabilityForRange } from "@/lib/availability";
import { db } from "@/lib/db";
import { addDaysKey, todayKey } from "@/lib/time";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const url = new URL(request.url);
  const slug = url.searchParams.get("slug");
  const serviceId = url.searchParams.get("serviceId");
  const staffId = url.searchParams.get("staffId");
  const date = url.searchParams.get("date");
  const start = url.searchParams.get("start") ?? todayKey();
  const days = Math.min(45, Math.max(1, Number(url.searchParams.get("days") ?? 1) || 1));

  if (!slug || !serviceId) {
    return NextResponse.json({ error: "slug와 serviceId가 필요합니다." }, { status: 400 });
  }

  const tenant = await db.tenant.findUnique({ where: { slug }, select: { id: true } });
  if (!tenant) return NextResponse.json({ error: "매장을 찾을 수 없습니다." }, { status: 404 });

  const rangeStart = date ?? start;
  const rangeDays = date ? 1 : days;

  const result = await getAvailabilityForRange({
    tenantId: tenant.id,
    serviceId,
    staffId: staffId && staffId !== "any" ? staffId : null,
    startDate: rangeStart,
    days: rangeDays,
  });

  return NextResponse.json({
    start: rangeStart,
    end: addDaysKey(rangeStart, rangeDays - 1),
    days: result,
  });
}
