import { Search, UserPlus, Users } from "lucide-react";
import Link from "next/link";

import { ButtonLink, Card, EmptyState, Input, cn } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { formatCurrency, formatPhone } from "@/lib/format";
import { formatDateDot, kstInstant, todayKey, addDaysKey } from "@/lib/time";

export const metadata = { title: "고객" };

const SORTS = [
  { value: "recent", label: "최근 방문순" },
  { value: "spend", label: "결제 금액순" },
  { value: "visits", label: "방문 횟수순" },
  { value: "new", label: "최근 등록순" },
] as const;

export default async function CustomersPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; tag?: string; sort?: string; page?: string }>;
}) {
  const params = await searchParams;
  const ctx = await requireAuth();
  const tenantId = ctx.tenant.id;
  const q = (params.q ?? "").trim();
  const tag = params.tag ?? "";
  const sort = SORTS.some((item) => item.value === params.sort) ? (params.sort as string) : "recent";
  const page = Math.max(1, Number(params.page ?? 1) || 1);
  const pageSize = 25;

  const where = {
    tenantId,
    ...(tag ? { tags: { contains: tag } } : {}),
    ...(q ? { OR: [{ name: { contains: q } }, { phone: { contains: q.replace(/\D/g, "") } }] } : {}),
  };

  const monthStart = kstInstant(`${todayKey().slice(0, 7)}-01`);

  const [customers, total, allCount, vipCount, newCount, revenue] = await Promise.all([
    db.customer.findMany({
      where,
      orderBy:
        sort === "spend"
          ? { totalSpent: "desc" }
          : sort === "visits"
            ? { visitCount: "desc" }
            : sort === "new"
              ? { createdAt: "desc" }
              : { lastVisitAt: "desc" },
      skip: (page - 1) * pageSize,
      take: pageSize,
    }),
    db.customer.count({ where }),
    db.customer.count({ where: { tenantId } }),
    db.customer.count({ where: { tenantId, tags: { contains: "VIP" } } }),
    db.customer.count({ where: { tenantId, createdAt: { gte: monthStart } } }),
    db.customer.aggregate({ where: { tenantId }, _sum: { totalSpent: true } }),
  ]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const avgSpend = allCount > 0 ? Math.round((revenue._sum.totalSpent ?? 0) / allCount) : 0;

  function href(next: { tag?: string; sort?: string; q?: string; page?: number }) {
    const search = new URLSearchParams();
    const nextQ = next.q ?? q;
    const nextTag = next.tag ?? tag;
    const nextSort = next.sort ?? sort;
    if (nextQ) search.set("q", nextQ);
    if (nextTag) search.set("tag", nextTag);
    if (nextSort !== "recent") search.set("sort", nextSort);
    if (next.page && next.page > 1) search.set("page", String(next.page));
    return `/app/customers?${search.toString()}`;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">고객 360</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            전체 {allCount}명 · 이번 달 신규 {newCount}명 · VIP {vipCount}명 · 평균 결제 {formatCurrency(avgSpend)}
          </p>
        </div>
        <ButtonLink href="/app/crm?new=1" size="sm" variant="secondary">
          <UserPlus size={14} /> 고객 · 리드 추가
        </ButtonLink>
      </div>

      <Card className="flex flex-wrap items-center gap-2 p-3">
        <form action="/app/customers" className="relative min-w-[220px] flex-1">
          {tag ? <input type="hidden" name="tag" value={tag} /> : null}
          {sort !== "recent" ? <input type="hidden" name="sort" value={sort} /> : null}
          <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
          <Input name="q" defaultValue={q} placeholder="이름 · 연락처로 검색" className="h-8 pl-8 text-[12.5px]" />
        </form>
        <div className="flex flex-wrap items-center gap-1.5">
          {["", "VIP", "단골", "신규"].map((value) => (
            <Link key={value} href={href({ tag: value, page: 1 })} className={cn("chip", tag === value && "chip-active")}>
              {value || "전체"}
            </Link>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          {SORTS.map((item) => (
            <Link key={item.value} href={href({ sort: item.value, page: 1 })} className={cn("chip", sort === item.value && "chip-active")}>
              {item.label}
            </Link>
          ))}
        </div>
      </Card>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-left">
            <thead>
              <tr className="border-b border-[var(--line)] bg-[var(--surface-2)] text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                <th className="px-4 py-2.5">고객</th>
                <th className="px-4 py-2.5">태그</th>
                <th className="px-4 py-2.5 text-right">방문</th>
                <th className="px-4 py-2.5 text-right">누적 결제</th>
                <th className="px-4 py-2.5 text-right">노쇼</th>
                <th className="px-4 py-2.5">최근 방문</th>
                <th className="px-4 py-2.5">메모</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]">
              {customers.map((customer) => (
                <tr key={customer.id} className="table-row-hover text-[12.5px]">
                  <td className="px-4 py-2.5">
                    <Link href={`/app/customers/${customer.id}`} className="font-semibold text-[var(--ink)] hover:text-[var(--brand)]">
                      {customer.name}
                    </Link>
                    <p className="text-[11px] text-[var(--muted)]">{formatPhone(customer.phone)}</p>
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="flex flex-wrap gap-1">
                      {customer.tags
                        ? customer.tags.split(",").filter(Boolean).map((value) => (
                            <span key={value} className={cn("rounded px-1.5 py-0.5 text-[10px] font-medium", value === "VIP" ? "bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300" : "bg-[var(--surface-2)] text-[var(--ink-soft)]")}>
                              {value}
                            </span>
                          ))
                        : <span className="text-[11px] text-[var(--muted)]">—</span>}
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-[var(--ink-soft)]">{customer.visitCount}회</td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-[var(--ink)]">{formatCurrency(customer.totalSpent)}</td>
                  <td className={cn("px-4 py-2.5 text-right tabular-nums", customer.noShowCount > 0 ? "text-rose-600" : "text-[var(--muted)]")}>{customer.noShowCount}</td>
                  <td className="whitespace-nowrap px-4 py-2.5 text-[11.5px] text-[var(--muted)]">{customer.lastVisitAt ? formatDateDot(customer.lastVisitAt) : "방문 전"}</td>
                  <td className="max-w-[220px] px-4 py-2.5">
                    <p className="truncate text-[11.5px] text-[var(--muted)]">{customer.memo ?? "—"}</p>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {customers.length === 0 ? (
          <EmptyState icon={<Users size={18} />} title="고객이 없습니다" description="예약이 들어오면 고객이 자동으로 생성됩니다." />
        ) : null}
      </div>

      {totalPages > 1 ? (
        <div className="flex items-center justify-center gap-1.5">
          {Array.from({ length: totalPages }, (_, index) => index + 1).map((number) => (
            <Link
              key={number}
              href={href({ page: number })}
              className={cn(
                "flex h-7 min-w-7 items-center justify-center rounded-md px-2 text-[12px]",
                number === page ? "bg-[var(--ink)] font-semibold text-[var(--surface)]" : "text-[var(--ink-soft)] hover:bg-[var(--surface-2)]",
              )}
            >
              {number}
            </Link>
          ))}
        </div>
      ) : null}
    </div>
  );
}
