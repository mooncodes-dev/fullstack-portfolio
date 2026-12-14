import { ArrowLeft, Bell, CalendarPlus, CreditCard, Mail, Phone, Sparkles, Star } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";

import { CustomerNotes } from "@/components/customer-notes";
import { Avatar, Badge, ButtonLink, Card, CardHeader, EmptyState, Progress } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { BOOKING_STATUS_META, CHANNEL_LABELS, LEAD_STAGE_META, NOTIFICATION_KIND_LABELS } from "@/lib/constants";
import { db } from "@/lib/db";
import { formatCurrency, formatPhone, relativeTimeKo } from "@/lib/format";
import { formatDateKo, formatDateLongKo, formatTime, formatTimeKo } from "@/lib/time";

export const metadata = { title: "고객 프로필" };

export default async function CustomerDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const ctx = await requireAuth();
  const customer = await db.customer.findFirst({
    where: { id, tenantId: ctx.tenant.id },
    include: {
      bookings: {
        include: { service: { select: { name: true } }, staff: { select: { name: true, color: true } } },
        orderBy: { startAt: "desc" },
        take: 40,
      },
      leads: {
        include: { activities: { orderBy: { createdAt: "desc" }, take: 12 }, owner: { select: { name: true } }, interest: { select: { name: true } } },
        orderBy: { updatedAt: "desc" },
        take: 1,
      },
      logs: { orderBy: { sentAt: "desc" }, take: 8 },
      payments: { orderBy: { paidAt: "desc" }, take: 6 },
    },
  });
  if (!customer) notFound();

  const lead = customer.leads[0];
  const completed = customer.bookings.filter((booking) => booking.status === "COMPLETED");
  const avgTicket = completed.length ? Math.round(customer.totalSpent / completed.length) : 0;
  const noShows = customer.bookings.filter((booking) => booking.status === "NO_SHOW").length;
  const lastVisit = customer.lastVisitAt;
  const daysSince = lastVisit ? Math.floor((Date.now() - lastVisit.getTime()) / 86_400_000) : null;

  const serviceCounts = new Map<string, number>();
  for (const booking of completed) {
    serviceCounts.set(booking.service.name, (serviceCounts.get(booking.service.name) ?? 0) + 1);
  }
  const topServices = [...serviceCounts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4);
  const maxServiceCount = Math.max(...topServices.map(([, count]) => count), 1);
  const upcoming = customer.bookings.filter((booking) => booking.startAt > new Date() && booking.status !== "CANCELLED").sort((a, b) => a.startAt.getTime() - b.startAt.getTime());

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-[12px] text-[var(--muted)]">
        <Link href="/app/customers" className="inline-flex items-center gap-1 hover:text-[var(--ink)]">
          <ArrowLeft size={13} /> 고객 목록
        </Link>
        <span>/</span>
        <span className="text-[var(--ink-soft)]">{customer.name}</span>
      </div>

      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <Avatar name={customer.name} size={54} />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">{customer.name}</h1>
                {customer.tags
                  ? customer.tags.split(",").filter(Boolean).map((tag) => (
                      <Badge key={tag} tone={tag === "VIP" ? "warning" : "neutral"}>
                        {tag === "VIP" ? <Star size={10} /> : null}
                        {tag}
                      </Badge>
                    ))
                  : null}
                {lead ? <Badge tone={LEAD_STAGE_META[lead.stage as keyof typeof LEAD_STAGE_META]?.tone ?? "neutral"}>{LEAD_STAGE_META[lead.stage as keyof typeof LEAD_STAGE_META]?.label ?? lead.stage}</Badge> : null}
              </div>
              <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-[var(--muted)]">
                <span className="inline-flex items-center gap-1">
                  <Phone size={11} /> {formatPhone(customer.phone)}
                </span>
                {customer.email ? (
                  <span className="inline-flex items-center gap-1">
                    <Mail size={11} /> {customer.email}
                  </span>
                ) : null}
                <span>가입 {formatDateKo(customer.createdAt)} · 유입 {CHANNEL_LABELS[customer.source] ?? customer.source}</span>
                {daysSince !== null ? <span>마지막 방문 {daysSince}일 전</span> : null}
              </div>
            </div>
          </div>
          <div className="flex gap-2">
            <ButtonLink href="/app/calendar?new=1" size="sm" variant="secondary">
              <CalendarPlus size={14} /> 예약 등록
            </ButtonLink>
            <ButtonLink href={`/app/crm?stage=${lead?.stage ?? "NEW"}`} size="sm">
              CRM에서 보기
            </ButtonLink>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 border-t border-[var(--line)] pt-4 sm:grid-cols-4">
          {[
            { label: "누적 방문", value: `${customer.visitCount}회` },
            { label: "누적 결제", value: formatCurrency(customer.totalSpent) },
            { label: "평균 객단가", value: formatCurrency(avgTicket) },
            { label: "노쇼", value: `${noShows}회` },
          ].map((item) => (
            <div key={item.label}>
              <p className="text-[11px] text-[var(--muted)]">{item.label}</p>
              <p className="mt-0.5 text-[17px] font-bold tabular-nums tracking-[-0.02em] text-[var(--ink)]">{item.value}</p>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader title="예약 이력" description={`총 ${customer.bookings.length}건 · 최근 40건`} icon={<Sparkles size={15} />} />
            <ol className="relative px-5 py-4">
              <div className="absolute bottom-6 left-[29px] top-6 w-px bg-[var(--line)]" />
              {customer.bookings.map((booking) => {
                const meta = BOOKING_STATUS_META[booking.status as keyof typeof BOOKING_STATUS_META];
                return (
                  <li key={booking.id} className="relative flex gap-3 pb-4 last:pb-0">
                    <span className={`relative z-10 mt-1.5 h-2 w-2 shrink-0 rounded-full ring-4 ring-[var(--surface)] ${meta.dot}`} />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-[12.5px] font-semibold text-[var(--ink)]">
                          {formatDateKo(booking.startAt)} {formatTime(booking.startAt)}
                        </p>
                        <Badge tone={meta.tone}>{meta.label}</Badge>
                        <span className="text-[10.5px] text-[var(--muted)]">{booking.code}</span>
                      </div>
                      <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">
                        {booking.service.name} · {booking.staff.name} · {formatCurrency(booking.price)}
                        {booking.depositAmount > 0 ? ` (예약금 ${formatCurrency(booking.depositAmount)})` : ""}
                      </p>
                      {booking.requestNote ? <p className="mt-0.5 truncate text-[11px] text-[var(--ink-soft)]">요청: {booking.requestNote}</p> : null}
                    </div>
                  </li>
                );
              })}
              {customer.bookings.length === 0 ? <EmptyState title="아직 예약 이력이 없습니다" description="첫 예약을 등록해 보세요." /> : null}
            </ol>
          </Card>

          <Card>
            <CardHeader title="알림 발송 이력" description="알림톡 · 문자 발송 로그" icon={<Bell size={15} />} />
            <ul className="divide-y divide-[var(--line)]">
              {customer.logs.map((log) => (
                <li key={log.id} className="px-5 py-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[12px] font-medium text-[var(--ink)]">{NOTIFICATION_KIND_LABELS[log.kind] ?? log.kind}</p>
                    <span className="text-[10.5px] text-[var(--muted)]">{formatDateKo(log.sentAt)} {formatTimeKo(log.sentAt)}</span>
                  </div>
                  <p className="mt-0.5 line-clamp-2 whitespace-pre-wrap text-[11px] text-[var(--muted)]">{log.body}</p>
                </li>
              ))}
              {customer.logs.length === 0 ? <li className="px-5 py-6 text-center text-[12px] text-[var(--muted)]">발송 이력이 없습니다.</li> : null}
            </ul>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="메모 · 태그" description="응대에 필요한 정보" />
            <div className="p-5">
              <CustomerNotes customerId={customer.id} memo={customer.memo ?? ""} tags={customer.tags} />
            </div>
          </Card>

          {upcoming.length > 0 ? (
            <Card>
              <CardHeader title="다가오는 예약" description={`${upcoming.length}건`} />
              <ul className="divide-y divide-[var(--line)]">
                {upcoming.slice(0, 3).map((booking) => (
                  <li key={booking.id} className="px-5 py-2.5">
                    <p className="text-[12px] font-semibold text-[var(--ink)]">
                      {formatDateKo(booking.startAt)} {formatTime(booking.startAt)} · {booking.service.name}
                    </p>
                    <p className="text-[11px] text-[var(--muted)]">
                      {booking.staff.name} · {booking.code} · {booking.status === "PENDING" ? "확정 대기" : "확정"}
                    </p>
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}

          <Card>
            <CardHeader title="선호 서비스" description="방문 완료 기준" />
            <div className="space-y-2.5 px-5 py-4">
              {topServices.map(([name, count]) => (
                <div key={name}>
                  <div className="mb-1 flex items-center justify-between text-[11.5px]">
                    <span className="text-[var(--ink-soft)]">{name}</span>
                    <span className="tabular-nums text-[var(--muted)]">{count}회</span>
                  </div>
                  <Progress value={(count / maxServiceCount) * 100} />
                </div>
              ))}
              {topServices.length === 0 ? <p className="text-[12px] text-[var(--muted)]">데이터가 부족합니다.</p> : null}
            </div>
          </Card>

          <Card>
            <CardHeader title="결제 내역" description="예약금 · 환불" icon={<CreditCard size={15} />} />
            <ul className="divide-y divide-[var(--line)]">
              {customer.payments.map((payment) => (
                <li key={payment.id} className="flex items-center justify-between px-5 py-2.5">
                  <div>
                    <p className="text-[12px] font-medium text-[var(--ink)]">{formatCurrency(payment.amount)}</p>
                    <p className="text-[10.5px] text-[var(--muted)]">
                      {payment.receiptNo} · {payment.method === "CARD" ? `카드 ****${payment.cardLast4}` : payment.method}
                    </p>
                  </div>
                  <Badge tone={payment.status === "PAID" ? "success" : payment.status === "REFUNDED" ? "warning" : "neutral"}>
                    {payment.status === "PAID" ? "결제" : payment.status === "REFUNDED" ? "환불" : payment.status}
                  </Badge>
                </li>
              ))}
              {customer.payments.length === 0 ? <li className="px-5 py-6 text-center text-[12px] text-[var(--muted)]">결제 내역이 없습니다.</li> : null}
            </ul>
          </Card>

          {lead ? (
            <Card>
              <CardHeader title="상담 타임라인" description={lead.interest?.name ? `관심: ${lead.interest.name}` : "CRM 활동"} />
              <ul className="divide-y divide-[var(--line)]">
                {lead.activities.map((activity) => (
                  <li key={activity.id} className="px-5 py-2.5">
                    <p className="text-[11.5px] text-[var(--ink-soft)]">{activity.body}</p>
                    <p className="mt-0.5 text-[10.5px] text-[var(--muted)]">
                      {activity.actor} · {relativeTimeKo(activity.createdAt)}
                    </p>
                  </li>
                ))}
                {lead.activities.length === 0 ? <li className="px-5 py-6 text-center text-[12px] text-[var(--muted)]">활동 기록이 없습니다.</li> : null}
              </ul>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  );
}
