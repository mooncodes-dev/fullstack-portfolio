import { ArrowUpRight, Bell, Bot, CalendarCheck, CalendarPlus, CircleAlert, Clock, MessageSquare, Users } from "lucide-react";
import Link from "next/link";

import { getAnalytics, getCareDueCustomers, getDashboardStats } from "@/lib/analytics";
import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { BOOKING_STATUS_META, CHANNEL_LABELS, LEAD_STAGE_META, LEAD_STAGES } from "@/lib/constants";
import { formatCompactCurrency, formatCurrency } from "@/lib/format";
import { formatDateKo, formatDateLongKo, formatTime, formatTimeKo, kstInstant, todayKey, addDaysKey } from "@/lib/time";
import { Sparkline } from "@/components/charts";
import { ButtonLink, Card, CardHeader, EmptyState, Kpi, Badge, Progress } from "@/components/ui";

export const metadata = { title: "대시보드" };

export default async function DashboardPage({ searchParams }: { searchParams: Promise<{ welcome?: string }> }) {
  const { welcome } = await searchParams;
  const ctx = await requireAuth();
  const tenantId = ctx.tenant.id;
  const today = todayKey();
  const dayStart = kstInstant(today);

  const [stats, analytics, care, sentToday, upcoming, conversations, tenant] = await Promise.all([
    getDashboardStats(tenantId),
    getAnalytics(tenantId, 7),
    getCareDueCustomers(tenantId, 5),
    db.notificationLog.count({ where: { tenantId, sentAt: { gte: dayStart }, status: "SENT" } }),
    db.booking.findMany({
      where: { tenantId, status: "CONFIRMED", startAt: { gte: new Date(), lte: kstInstant(addDaysKey(today, 2)) } },
      include: { customer: true, service: true },
      orderBy: { startAt: "asc" },
      take: 3,
    }),
    db.conversation.findMany({
      where: { tenantId },
      include: { messages: { orderBy: { createdAt: "desc" }, take: 1 } },
      orderBy: { lastMessageAt: "desc" },
      take: 3,
    }),
    db.tenant.findUnique({ where: { id: tenantId }, select: { name: true, slug: true, businessType: true } }),
  ]);

  const hour = new Date().getHours();
  const greeting = hour < 11 ? "좋은 아침이에요" : hour < 18 ? "안녕하세요" : "수고 많으셨어요";
  const weekSpark = analytics.series.map((entry) => entry.revenue);
  const maxStage = Math.max(...LEAD_STAGES.map((stage) => analytics.stageCounts[stage] ?? 0), 1);
  const todayBookings = stats.todayBookings.filter((booking) => booking.status !== "CANCELLED");
  const remaining = stats.todayBookings.filter((booking) => booking.startAt > new Date() && booking.status !== "CANCELLED").length;

  return (
    <div className="space-y-5">
      {welcome ? (
        <div className="flex items-start gap-3 rounded-xl border border-[var(--brand)]/25 bg-[var(--brand-soft)] px-4 py-3">
          <CircleAlert size={16} className="mt-0.5 text-[var(--brand-ink)]" />
          <div className="text-[12.5px] leading-relaxed text-[var(--brand-ink)]">
            <strong className="font-semibold">매장이 준비되었습니다.</strong> 예약 페이지가 <code className="rounded bg-white/60 px-1 py-0.5 text-[11.5px] dark:bg-black/20">/book/{tenant?.slug}</code> 에
            생성되었어요. 설정에서 서비스·영업시간을 확인하고 위젯 코드를 복사해 홈페이지에 붙여보세요.
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11.5px] font-medium text-[var(--muted)]">{formatDateLongKo(today)}</p>
          <h1 className="mt-1 text-[23px] font-bold tracking-[-0.035em] text-[var(--ink)]">
            {greeting}, {ctx.user.name} 님
          </h1>
          <p className="mt-1 text-[12.5px] text-[var(--muted)]">
            오늘 예약 {todayBookings.length}건 · 남은 예약 {remaining}건 · 발송된 알림 {sentToday}건
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ButtonLink href="/app/calendar?new=1" variant="secondary" size="sm">
            <CalendarPlus size={14} /> 예약 등록
          </ButtonLink>
          <ButtonLink href={`/book/${tenant?.slug}`} target="_blank" size="sm">
            예약 페이지 열기 <ArrowUpRight size={13} />
          </ButtonLink>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi
          label="오늘 예약"
          value={`${todayBookings.length}건`}
          hint={`확정 ${stats.todayConfirmed} · 확정 대기 ${stats.todayNoShowRisk}`}
          icon={<CalendarCheck size={14} />}
          tone="brand"
        />
        <Kpi
          label="오늘 매출"
          value={formatCurrency(stats.todayRevenue)}
          hint={`이번 주 누적 ${formatCompactCurrency(stats.weekRevenue)}`}
          icon={<ArrowUpRight size={14} />}
        />
        <Kpi
          label="신규 문의 (CRM)"
          value={`${stats.pendingLeads}건`}
          hint={`재방문 케어 대상 ${stats.careLeads}명 · 파이프라인 ${formatCompactCurrency(stats.pipelineValue)}`}
          icon={<Users size={14} />}
        />
        <Kpi
          label="오늘 AI 상담"
          value={`${stats.conversationsToday}건`}
          hint={stats.handoffConversations > 0 ? `상담원 연결 요청 ${stats.handoffConversations}건` : "24시간 자동 응대 중"}
          icon={<Bot size={14} />}
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.7fr_1fr]">
        <Card>
          <CardHeader
            title="오늘의 예약"
            description={`${formatDateKo(today)} · 담당자·시간순`}
            action={
              <Link href="/app/calendar" className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--brand)] hover:underline">
                캘린더 <ArrowUpRight size={12} />
              </Link>
            }
          />
          {todayBookings.length === 0 ? (
            <EmptyState
              icon={<CalendarCheck size={18} />}
              title="오늘 예약이 없습니다"
              description="예약 페이지를 공유하거나 직접 예약을 등록해 보세요."
              action={<ButtonLink href="/app/calendar?new=1" size="sm"><CalendarPlus size={14} /> 예약 등록</ButtonLink>}
            />
          ) : (
            <ul className="divide-y divide-[var(--line)]">
              {todayBookings.slice(0, 7).map((booking) => {
                const meta = BOOKING_STATUS_META[booking.status as keyof typeof BOOKING_STATUS_META];
                const past = booking.startAt < new Date();
                return (
                  <li key={booking.id}>
                    <Link href={`/app/bookings?q=${booking.code}`} className="table-row-hover flex items-center gap-3 px-5 py-3">
                      <div className="w-12 shrink-0">
                        <p className={`text-[13.5px] font-semibold tabular-nums ${past ? "text-[var(--muted)]" : "text-[var(--ink)]"}`}>{formatTime(booking.startAt)}</p>
                        <p className="text-[10.5px] text-[var(--muted)]">{formatTime(booking.endAt)}</p>
                      </div>
                      <span className="h-8 w-1 shrink-0 rounded-full" style={{ background: booking.staff.color }} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[13px] font-semibold text-[var(--ink)]">
                          {booking.customer.name}
                          {booking.customer.tags.includes("VIP") ? <span className="ml-1.5 rounded bg-amber-50 px-1 text-[9.5px] font-semibold text-amber-700 dark:bg-amber-500/10 dark:text-amber-300">VIP</span> : null}
                        </p>
                        <p className="truncate text-[11.5px] text-[var(--muted)]">
                          {booking.service.name} · {booking.staff.name}
                        </p>
                      </div>
                      <div className="hidden text-right sm:block">
                        <p className="text-[12px] font-medium tabular-nums text-[var(--ink-soft)]">{formatCurrency(booking.price)}</p>
                        <p className="text-[10.5px] text-[var(--muted)]">{CHANNEL_LABELS[booking.channel] ?? booking.channel}</p>
                      </div>
                      <Badge tone={meta.tone} dot={meta.dot}>
                        {meta.label}
                      </Badge>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
          {todayBookings.length > 7 ? (
            <div className="border-t border-[var(--line)] px-5 py-2.5 text-center">
              <Link href="/app/bookings" className="text-[12px] font-medium text-[var(--brand)] hover:underline">
                전체 {todayBookings.length}건 보기
              </Link>
            </div>
          ) : null}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader
              title="AI 고객응대"
              description="24시간 자동 상담"
              icon={<Bot size={15} />}
              action={<Badge tone="success" dot="bg-emerald-500">가동 중</Badge>}
            />
            <div className="grid grid-cols-3 divide-x divide-[var(--line)] border-b border-[var(--line)]">
              {[
                { label: "오늘 대화", value: stats.conversationsToday },
                { label: "상담원 연결", value: stats.handoffConversations },
                { label: "미처리 티켓", value: stats.openTickets },
              ].map((item) => (
                <div key={item.label} className="px-3 py-3 text-center">
                  <p className="text-[17px] font-bold tabular-nums text-[var(--ink)]">{item.value}</p>
                  <p className="mt-0.5 text-[10.5px] text-[var(--muted)]">{item.label}</p>
                </div>
              ))}
            </div>
            <ul className="divide-y divide-[var(--line)]">
              {conversations.map((conversation) => (
                <li key={conversation.id}>
                  <Link href="/app/assistant" className="table-row-hover block px-4 py-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-[12px] font-medium text-[var(--ink)]">
                        {conversation.visitorName ?? "익명 방문자"}
                        <span className="ml-1.5 text-[10px] font-normal text-[var(--muted)]">{formatTimeKo(conversation.lastMessageAt)}</span>
                      </p>
                      {conversation.status === "HANDOFF" ? <Badge tone="warning">연결 요청</Badge> : null}
                    </div>
                    <p className="mt-0.5 truncate text-[11.5px] text-[var(--muted)]">{conversation.messages[0]?.content ?? ""}</p>
                  </Link>
                </li>
              ))}
              {conversations.length === 0 ? <li className="px-4 py-6 text-center text-[12px] text-[var(--muted)]">아직 대화가 없습니다.</li> : null}
            </ul>
            <div className="border-t border-[var(--line)] px-4 py-2.5">
              <Link href="/app/assistant" className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--brand)] hover:underline">
                상담 로그 · 지식베이스 <ArrowUpRight size={12} />
              </Link>
            </div>
          </Card>

          <Card>
            <CardHeader title="파이프라인" description="CRM 리드 단계" action={<Link href="/app/crm" className="text-[11.5px] font-medium text-[var(--brand)] hover:underline">열기</Link>} />
            <div className="space-y-2.5 px-4 py-3.5">
              {LEAD_STAGES.map((stage) => {
                const count = analytics.stageCounts[stage] ?? 0;
                const meta = LEAD_STAGE_META[stage];
                return (
                  <Link key={stage} href={`/app/crm?stage=${stage}`} className="block">
                    <div className="mb-1 flex items-center justify-between text-[11.5px]">
                      <span className="flex items-center gap-1.5 text-[var(--ink-soft)]">
                        <span className={`h-1.5 w-1.5 rounded-full ${meta.accent}`} />
                        {meta.label}
                      </span>
                      <span className="font-semibold tabular-nums text-[var(--ink)]">{count}</span>
                    </div>
                    <Progress value={(count / maxStage) * 100} tone={stage === "CHURNED" ? "danger" : stage === "CARE" ? "warning" : stage === "VISITED" ? "success" : "brand"} />
                  </Link>
                );
              })}
            </div>
          </Card>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.7fr_1fr]">
        <Card>
          <CardHeader
            title="매출 추이"
            description={`최근 7일 · ${formatCurrency(analytics.revenue)}`}
            action={
              <Link href="/app/analytics" className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--brand)] hover:underline">
                분석 <ArrowUpRight size={12} />
              </Link>
            }
          />
          <div className="px-5 pb-2 pt-4">
            <div className="flex items-baseline gap-2">
              <span className="text-[26px] font-bold tracking-[-0.03em] tabular-nums text-[var(--ink)]">{formatCurrency(analytics.revenue)}</span>
              {analytics.revenuePrev > 0 ? (
                <span className={`text-[11.5px] font-semibold ${analytics.revenue >= analytics.revenuePrev ? "text-emerald-600" : "text-rose-600"}`}>
                  {analytics.revenue >= analytics.revenuePrev ? "↑" : "↓"} 전주 대비{" "}
                  {Math.abs(Math.round(((analytics.revenue - analytics.revenuePrev) / analytics.revenuePrev) * 100))}%
                </span>
              ) : null}
            </div>
            <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">
              방문 완료 {analytics.completed}건 · 객단가 {formatCurrency(analytics.avgTicket)}
            </p>
            <Sparkline data={weekSpark} height={112} />
            <div className="mt-1 flex justify-between text-[10px] text-[var(--muted)]">
              {analytics.series.map((entry) => (
                <span key={entry.date}>{entry.date.slice(5).replace("-", "/")}</span>
              ))}
            </div>
          </div>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="노쇼 방지 알림" description="자동 리마인더" icon={<Bell size={15} />} action={<Link href="/app/messages" className="text-[11.5px] font-medium text-[var(--brand)] hover:underline">설정</Link>} />
            <ul className="divide-y divide-[var(--line)]">
              {upcoming.map((booking) => (
                <li key={booking.id} className="flex items-center gap-3 px-4 py-2.5">
                  <Clock size={14} className="text-[var(--muted)]" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[12px] font-medium text-[var(--ink)]">{booking.customer.name} · {booking.service.name}</p>
                    <p className="text-[11px] text-[var(--muted)]">
                      {formatDateKo(booking.startAt)} {formatTime(booking.startAt)}
                    </p>
                  </div>
                  <Badge tone={booking.d1Sent ? "success" : "neutral"}>{booking.d1Sent ? "발송됨" : "예정"}</Badge>
                </li>
              ))}
              {upcoming.length === 0 ? <li className="px-4 py-6 text-center text-[12px] text-[var(--muted)]">예정된 리마인더가 없습니다.</li> : null}
            </ul>
          </Card>

          <Card>
            <CardHeader title="재방문 케어" description="주기 경과 고객" action={<Link href="/app/crm?stage=CARE" className="text-[11.5px] font-medium text-[var(--brand)] hover:underline">전체</Link>} />
            <ul className="divide-y divide-[var(--line)]">
              {care.map((customer) => {
                const days = customer.lastVisitAt ? Math.round((Date.now() - customer.lastVisitAt.getTime()) / 86_400_000) : 0;
                return (
                  <li key={customer.id}>
                    <Link href={`/app/customers/${customer.id}`} className="table-row-hover flex items-center justify-between gap-2 px-4 py-2.5">
                      <div className="min-w-0">
                        <p className="truncate text-[12px] font-medium text-[var(--ink)]">{customer.name}</p>
                        <p className="text-[11px] text-[var(--muted)]">마지막 방문 {days}일 전 · {customer.visitCount}회</p>
                      </div>
                      <span className="text-[11px] font-semibold text-[var(--brand)]">리콜</span>
                    </Link>
                  </li>
                );
              })}
              {care.length === 0 ? <li className="px-4 py-6 text-center text-[12px] text-[var(--muted)]">케어 대상이 없습니다.</li> : null}
            </ul>
          </Card>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Link href="/app/bookings" className="card card-hover flex items-center gap-3 p-4">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--brand-soft)] text-[var(--brand-ink)]">
            <CalendarCheck size={16} />
          </span>
          <div>
            <p className="text-[13px] font-semibold text-[var(--ink)]">예약 관리</p>
            <p className="text-[11.5px] text-[var(--muted)]">전체 예약 · 상태 변경 · 노쇼 처리</p>
          </div>
        </Link>
        <Link href="/app/customers" className="card card-hover flex items-center gap-3 p-4">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--brand-soft)] text-[var(--brand-ink)]">
            <Users size={16} />
          </span>
          <div>
            <p className="text-[13px] font-semibold text-[var(--ink)]">고객 360</p>
            <p className="text-[11.5px] text-[var(--muted)]">방문 이력 · 결제 · 메모</p>
          </div>
        </Link>
        <Link href="/app/assistant" className="card card-hover flex items-center gap-3 p-4">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--brand-soft)] text-[var(--brand-ink)]">
            <MessageSquare size={16} />
          </span>
          <div>
            <p className="text-[13px] font-semibold text-[var(--ink)]">AI 상담</p>
            <p className="text-[11.5px] text-[var(--muted)]">대화 로그 · FAQ 학습</p>
          </div>
        </Link>
      </div>
    </div>
  );
}
