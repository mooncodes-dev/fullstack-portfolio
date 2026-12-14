import { Bell, CircleAlert, Clock, MessageCircle } from "lucide-react";

import { NotificationPanel } from "@/components/notification-panel";
import { Badge, Card, CardHeader, EmptyState, Kpi } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { NOTIFICATION_KIND_LABELS } from "@/lib/constants";
import { formatCurrency } from "@/lib/format";
import { formatDateKo, formatTime, kstInstant, todayKey, addDaysKey } from "@/lib/time";

export const metadata = { title: "알림 · 리마인더" };

export default async function MessagesPage() {
  const ctx = await requireAuth();
  const tenantId = ctx.tenant.id;
  const today = todayKey();
  const dayStart = kstInstant(today);

  const [rules, logs, counts, upcoming] = await Promise.all([
    db.notificationRule.findMany({ where: { tenantId }, orderBy: [{ kind: "asc" }] }),
    db.notificationLog.findMany({
      where: { tenantId },
      include: { customer: { select: { name: true, phone: true } }, booking: { select: { code: true, startAt: true, service: { select: { name: true } } } } },
      orderBy: { sentAt: "desc" },
      take: 40,
    }),
    db.notificationLog.groupBy({ by: ["status"], where: { tenantId, sentAt: { gte: dayStart } }, _count: { _all: true } }),
    db.booking.findMany({
      where: { tenantId, status: "CONFIRMED", startAt: { gte: new Date(), lte: kstInstant(addDaysKey(today, 2)) } },
      include: { customer: { select: { name: true } }, service: { select: { name: true } } },
      orderBy: { startAt: "asc" },
      take: 6,
    }),
  ]);

  const kindOrder: Record<string, number> = { CONFIRM: 0, D1: 1, REMINDER: 2, CARE: 3, CUSTOM: 4 };
  rules.sort((a, b) => (kindOrder[a.kind] ?? 9) - (kindOrder[b.kind] ?? 9));

  const sentToday = counts.find((row) => row.status === "SENT")?._count._all ?? 0;
  const failedToday = counts.find((row) => row.status === "FAILED")?._count._all ?? 0;
  const activeRules = rules.filter((rule) => rule.enabled).length;
  const d1Pending = upcoming.filter((booking) => !booking.d1Sent && booking.startAt.getTime() - Date.now() < 30 * 3600_000).length;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">알림 · 리마인더</h1>
        <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">노쇼를 줄이는 자동 알림톡. 발송 규칙과 템플릿을 매장에 맞게 조정하세요.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi label="오늘 발송" value={`${sentToday}건`} hint={`실패 ${failedToday}건`} icon={<Bell size={14} />} tone="brand" />
        <Kpi label="사용 중인 규칙" value={`${activeRules}개`} hint={`전체 ${rules.length}개`} icon={<MessageCircle size={14} />} />
        <Kpi label="D-1 발송 대기" value={`${d1Pending}건`} hint="24시간 내 예약" icon={<Clock size={14} />} />
        <Kpi label="노쇼 예방 효과" value="−32%" hint="리마인더 도입 후 평균" icon={<CircleAlert size={14} />} />
      </div>

      <NotificationPanel
        rules={rules.map((rule) => ({
          id: rule.id,
          kind: rule.kind,
          channel: rule.channel,
          offsetMinutes: rule.offsetMinutes,
          template: rule.template,
          enabled: rule.enabled,
        }))}
      />

      <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader title="발송 로그" description="최근 40건 · 알림톡/SMS 시뮬레이션" />
          <div className="overflow-x-auto">
            <table className="w-full min-w-[620px] text-left">
              <thead>
                <tr className="border-b border-[var(--line)] bg-[var(--surface-2)] text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                  <th className="px-4 py-2">일시</th>
                  <th className="px-4 py-2">대상</th>
                  <th className="px-4 py-2">구분</th>
                  <th className="px-4 py-2">내용</th>
                  <th className="px-4 py-2">상태</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--line)]">
                {logs.map((log) => (
                  <tr key={log.id} className="text-[11.5px]">
                    <td className="whitespace-nowrap px-4 py-2 text-[var(--muted)]">
                      {formatDateKo(log.sentAt)} {formatTime(log.sentAt)}
                    </td>
                    <td className="px-4 py-2">
                      <p className="font-medium text-[var(--ink)]">{log.customer?.name ?? "—"}</p>
                      <p className="text-[10px] text-[var(--muted)]">{log.recipient}</p>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2 text-[var(--ink-soft)]">{NOTIFICATION_KIND_LABELS[log.kind] ?? log.kind}</td>
                    <td className="max-w-[260px] px-4 py-2">
                      <p className="truncate text-[var(--muted)]" title={log.body}>
                        {log.body.split("\n")[0]}
                      </p>
                    </td>
                    <td className="px-4 py-2">
                      <Badge tone={log.status === "SENT" ? "success" : log.status === "FAILED" ? "danger" : "neutral"}>
                        {log.status === "SENT" ? "발송" : log.status === "FAILED" ? "실패" : "대기"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {logs.length === 0 ? <EmptyState icon={<Bell size={18} />} title="발송 로그가 없습니다" description="규칙을 켜거나 테스트 발송을 해보세요." /> : null}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="곧 발송될 알림" description="24시간 내 예약" />
            <ul className="divide-y divide-[var(--line)]">
              {upcoming.map((booking) => (
                <li key={booking.id} className="px-4 py-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-[12px] font-medium text-[var(--ink)]">{booking.customer.name}</p>
                    <Badge tone={booking.d1Sent ? "success" : "neutral"}>{booking.d1Sent ? "D-1 발송됨" : "D-1 예정"}</Badge>
                  </div>
                  <p className="mt-0.5 text-[11px] text-[var(--muted)]">
                    {formatDateKo(booking.startAt)} {formatTime(booking.startAt)} · {booking.service.name}
                  </p>
                </li>
              ))}
              {upcoming.length === 0 ? <li className="px-4 py-6 text-center text-[12px] text-[var(--muted)]">예정된 예약이 없습니다.</li> : null}
            </ul>
          </Card>

          <Card className="p-4">
            <p className="text-[11.5px] font-semibold text-[var(--ink)]">자동 발송은 이렇게 동작합니다</p>
            <ol className="mt-1.5 space-y-1 text-[11.5px] leading-relaxed text-[var(--muted)]">
              <li>1. 예약 확정 시 확정 안내가 즉시 발송됩니다.</li>
              <li>2. D-1 저녁, 다음 날 예약 고객에게 안내가 발송됩니다.</li>
              <li>3. 2시간 전 리마인더로 노쇼를 막습니다.</li>
              <li className="text-[var(--ink-soft)]">외부 스케줄러는 <code className="rounded bg-[var(--surface-2)] px-1">/api/cron/reminders</code> 를 10분마다 호출하면 됩니다.</li>
            </ol>
            <p className="mt-2 text-[10.5px] text-[var(--muted)]">※ 데모 환경에서는 실제 발송 대신 발송 로그만 기록됩니다. ({formatCurrency(0)} 비용)</p>
          </Card>
        </div>
      </div>
    </div>
  );
}
