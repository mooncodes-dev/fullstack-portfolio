import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { getAnalytics } from "@/lib/analytics";
import { addDaysKey, formatDateKo, formatTime, kstInstant, todayKey } from "@/lib/time";
import { BOOKING_STATUS_META, CHANNEL_LABELS } from "@/lib/constants";

export const dynamic = "force-dynamic";

function csv(rows: (string | number)[][]): string {
  const escape = (value: string | number) => {
    const text = String(value ?? "");
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  return `\uFEFF${rows.map((row) => row.map(escape).join(",")).join("\r\n")}`;
}

export async function GET(request: Request) {
  const ctx = await requireAuth();
  const url = new URL(request.url);
  const kind = url.pathname.split("/").pop();

  if (kind === "customers") {
    const customers = await db.customer.findMany({ where: { tenantId: ctx.tenant.id }, orderBy: { totalSpent: "desc" } });
    const rows: (string | number)[][] = [["이름", "연락처", "이메일", "태그", "방문횟수", "누적결제", "노쇼", "최근방문", "메모"]];
    for (const customer of customers) {
      rows.push([
        customer.name,
        customer.phone,
        customer.email ?? "",
        customer.tags,
        customer.visitCount,
        customer.totalSpent,
        customer.noShowCount,
        customer.lastVisitAt ? formatDateKo(customer.lastVisitAt) : "",
        customer.memo ?? "",
      ]);
    }
    return new Response(csv(rows), {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="reserveflow-customers-${todayKey()}.csv"`,
      },
    });
  }

  if (kind === "analytics") {
    const days = Number(url.searchParams.get("days") ?? 30) === 7 ? 7 : Number(url.searchParams.get("days") ?? 30) === 90 ? 90 : 30;
    const data = await getAnalytics(ctx.tenant.id, days);
    const rows: (string | number)[][] = [["날짜", "예약건수", "방문완료", "매출"]];
    for (const entry of data.series) rows.push([entry.date, entry.bookings, entry.completed, entry.revenue]);
    rows.push([]);
    rows.push(["서비스", "건수", "매출"]);
    for (const service of data.topServices) rows.push([service.name, service.count, service.revenue]);
    return new Response(csv(rows), {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="reserveflow-analytics-${days}d-${todayKey()}.csv"`,
      },
    });
  }

  const range = url.searchParams.get("range") ?? "upcoming";
  const today = todayKey();
  const startAt =
    range === "upcoming"
      ? { gte: kstInstant(today) }
      : range === "today"
        ? { gte: kstInstant(today), lt: kstInstant(addDaysKey(today, 1)) }
        : range === "past"
          ? { lt: kstInstant(today) }
          : undefined;

  const bookings = await db.booking.findMany({
    where: { tenantId: ctx.tenant.id, ...(startAt ? { startAt } : {}) },
    include: { customer: true, service: true, staff: true },
    orderBy: { startAt: "asc" },
  });

  const rows: (string | number)[][] = [["예약번호", "날짜", "시작", "종료", "고객", "연락처", "서비스", "담당", "금액", "예약금", "예약금상태", "상태", "채널", "요청사항"]];
  for (const booking of bookings) {
    rows.push([
      booking.code,
      formatDateKo(booking.startAt),
      formatTime(booking.startAt),
      formatTime(booking.endAt),
      booking.customer.name,
      booking.customer.phone,
      booking.service.name,
      booking.staff.name,
      booking.price,
      booking.depositAmount,
      booking.paymentStatus,
      BOOKING_STATUS_META[booking.status as keyof typeof BOOKING_STATUS_META]?.label ?? booking.status,
      CHANNEL_LABELS[booking.channel] ?? booking.channel,
      booking.requestNote ?? "",
    ]);
  }

  return new Response(csv(rows), {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="reserveflow-bookings-${range}-${todayKey()}.csv"`,
    },
  });
}
