import { CalendarPlus, Download, Search } from "lucide-react";
import Link from "next/link";

import { BookingsTable, type BookingRow } from "@/components/bookings-table";
import { ButtonLink, Card, Input, cn } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { BOOKING_STATUSES, BOOKING_STATUS_META } from "@/lib/constants";
import { db } from "@/lib/db";
import { addDaysKey, formatDateKo, formatTime, kstInstant, todayKey } from "@/lib/time";

export const metadata = { title: "예약 관리" };

const RANGES = [
  { value: "upcoming", label: "예정" },
  { value: "today", label: "오늘" },
  { value: "past", label: "지난 예약" },
  { value: "all", label: "전체" },
] as const;

export default async function BookingsPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; status?: string; range?: string; page?: string }>;
}) {
  const params = await searchParams;
  const ctx = await requireAuth();
  const tenantId = ctx.tenant.id;
  const q = (params.q ?? "").trim();
  const status = BOOKING_STATUSES.includes((params.status ?? "") as never) ? params.status! : "";
  const range = ["upcoming", "today", "past", "all"].includes(params.range ?? "") ? params.range! : "upcoming";
  const page = Math.max(1, Number(params.page ?? 1) || 1);
  const pageSize = 25;

  const today = todayKey();
  const startFilter =
    range === "today"
      ? { gte: kstInstant(today), lt: kstInstant(addDaysKey(today, 1)) }
      : range === "upcoming"
        ? { gte: kstInstant(today) }
        : range === "past"
          ? { lt: kstInstant(today) }
          : undefined;

  const where = {
    tenantId,
    ...(status ? { status } : {}),
    ...(startFilter ? { startAt: startFilter } : {}),
    ...(q
      ? {
          OR: [
            { code: { contains: q } },
            { customer: { name: { contains: q } } },
            { customer: { phone: { contains: q.replace(/\D/g, "") } } },
            { service: { name: { contains: q } } },
          ],
        }
      : {}),
  };

  const [bookings, total, statusCounts] = await Promise.all([
    db.booking.findMany({
      where,
      include: {
        customer: { select: { id: true, name: true, phone: true } },
        service: { select: { name: true } },
        staff: { select: { name: true, color: true } },
      },
      orderBy: { startAt: range === "past" ? "desc" : "asc" },
      skip: (page - 1) * pageSize,
      take: pageSize,
    }),
    db.booking.count({ where }),
    db.booking.groupBy({ by: ["status"], where: { tenantId, ...(startFilter ? { startAt: startFilter } : {}) }, _count: { _all: true } }),
  ]);

  const rows: BookingRow[] = bookings.map((booking) => ({
    id: booking.id,
    code: booking.code,
    startAt: booking.startAt.toISOString(),
    endAt: booking.endAt.toISOString(),
    status: booking.status,
    channel: booking.channel,
    price: booking.price,
    depositAmount: booking.depositAmount,
    paymentStatus: booking.paymentStatus,
    customerId: booking.customer.id,
    customerName: booking.customer.name,
    customerPhone: booking.customer.phone,
    serviceName: booking.service.name,
    staffName: booking.staff.name,
    staffColor: booking.staff.color,
    dateLabel: formatDateKo(booking.startAt),
    timeLabel: `${formatTime(booking.startAt)}–${formatTime(booking.endAt)}`,
  }));

  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const countFor = (value: string) => statusCounts.find((row) => row.status === value)?._count._all ?? 0;

  function href(next: { status?: string; range?: string; q?: string; page?: number }) {
    const search = new URLSearchParams();
    const nextQ = next.q ?? q;
    const nextStatus = next.status ?? status;
    const nextRange = next.range ?? range;
    if (nextQ) search.set("q", nextQ);
    if (nextStatus) search.set("status", nextStatus);
    search.set("range", nextRange);
    if (next.page && next.page > 1) search.set("page", String(next.page));
    return `/app/bookings?${search.toString()}`;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">예약 관리</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            전체 {total}건 · 확정 {countFor("CONFIRMED")} · 완료 {countFor("COMPLETED")} · 노쇼 {countFor("NO_SHOW")}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a href={`/api/export/bookings?range=${range}`} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] bg-[var(--surface)] px-3 text-[12.5px] font-semibold text-[var(--ink)] hover:bg-[var(--surface-2)]">
            <Download size={13} /> CSV
          </a>
          <ButtonLink href="/app/calendar?new=1" size="sm">
            <CalendarPlus size={14} /> 예약 등록
          </ButtonLink>
        </div>
      </div>

      <div className="card p-3">
        <form action="/app/bookings" className="flex flex-wrap items-center gap-2">
          <input type="hidden" name="range" value={range} />
          <div className="relative min-w-[220px] flex-1">
            <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
            <Input name="q" defaultValue={q} placeholder="고객명 · 연락처 · 예약번호 · 서비스 검색" className="h-8 pl-8 text-[12.5px]" />
          </div>
          <select name="status" defaultValue={status} className="field h-8 w-auto py-0 text-[12px]">
            <option value="">전체 상태</option>
            {BOOKING_STATUSES.map((value) => (
              <option key={value} value={value}>
                {BOOKING_STATUS_META[value].label}
              </option>
            ))}
          </select>
          <button type="submit" className="inline-flex h-8 items-center rounded-lg bg-[var(--ink)] px-3 text-[12.5px] font-semibold text-[var(--surface)]">
            검색
          </button>
        </form>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {RANGES.map((item) => (
          <Link key={item.value} href={href({ range: item.value, page: 1 })} className={cn("chip", range === item.value && "chip-active")}>
            {item.label}
          </Link>
        ))}
        <span className="mx-1 h-4 w-px bg-[var(--line)]" />
        {BOOKING_STATUSES.map((value) => (
          <Link key={value} href={href({ status: status === value ? "" : value, page: 1 })} className={cn("chip", status === value && "chip-active")}>
            {BOOKING_STATUS_META[value].label}
            <span className="text-[10px] opacity-70">{countFor(value)}</span>
          </Link>
        ))}
      </div>

      <BookingsTable rows={rows} />

      {totalPages > 1 ? (
        <div className="flex items-center justify-center gap-1.5">
          {Array.from({ length: totalPages }, (_, index) => index + 1)
            .filter((number) => Math.abs(number - page) < 3 || number === 1 || number === totalPages)
            .map((number, index, list) => (
              <span key={number} className="flex items-center gap-1.5">
                {index > 0 && number - list[index - 1] > 1 ? <span className="text-[11px] text-[var(--muted)]">…</span> : null}
                <Link
                  href={href({ page: number })}
                  className={cn(
                    "flex h-7 min-w-7 items-center justify-center rounded-md px-2 text-[12px]",
                    number === page ? "bg-[var(--ink)] font-semibold text-[var(--surface)]" : "text-[var(--ink-soft)] hover:bg-[var(--surface-2)]",
                  )}
                >
                  {number}
                </Link>
              </span>
            ))}
        </div>
      ) : null}

      <Card className="p-4">
        <p className="text-[12px] leading-relaxed text-[var(--muted)]">
          예약 상태는 <strong className="text-[var(--ink-soft)]">확정 → 방문 완료</strong> 순서로 관리하세요. 노쇼 처리하면 고객 프로필의 노쇼 횟수와 CRM 단계가 자동으로
          갱신되고, 취소 시 결제된 예약금은 환불 처리됩니다.
        </p>
      </Card>
    </div>
  );
}
