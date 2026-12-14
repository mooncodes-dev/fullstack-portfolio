import { ArrowUpRight, CalendarCheck, ChartColumn, Download, Repeat, TrendingUp, Users, Wallet } from "lucide-react";
import Link from "next/link";

import { BarChart, Donut, HourHeatmap, LineChart } from "@/components/charts";
import { Badge, Card, CardHeader, Kpi, cn } from "@/components/ui";
import { getAnalytics } from "@/lib/analytics";
import { requireAuth } from "@/lib/auth";
import { CHANNEL_LABELS } from "@/lib/constants";
import { formatCompactCurrency, formatCurrency, formatNumber, formatPercent } from "@/lib/format";
import { formatDateKo, weekdayKo } from "@/lib/time";

export const metadata = { title: "매출 · 운영 분석" };

const RANGES = [
  { days: 7 as const, label: "7일" },
  { days: 30 as const, label: "30일" },
  { days: 90 as const, label: "90일" },
];

export default async function AnalyticsPage({ searchParams }: { searchParams: Promise<{ days?: string }> }) {
  const params = await searchParams;
  const ctx = await requireAuth();
  const days = params.days === "7" ? 7 : params.days === "90" ? 90 : 30;
  const data = await getAnalytics(ctx.tenant.id, days);

  const delta = data.revenuePrev > 0 ? ((data.revenue - data.revenuePrev) / data.revenuePrev) * 100 : null;
  const topService = data.topServices[0];
  const bestDay = [...data.weekdayMix].sort((a, b) => b.revenue - a.revenue)[0];
  const peakHour = [...data.peakHours].sort((a, b) => b.count - a.count)[0];
  const staffTotal = data.staffStats.reduce((sum, stat) => sum + stat.revenue, 0) || 1;

  const channelSegments = data.channelMix.slice(0, 4).map((entry, index) => ({
    label: CHANNEL_LABELS[entry.channel] ?? entry.channel,
    value: entry.count,
    color: ["#4F46E5", "#0EA5E9", "#10B981", "#F59E0B"][index % 4],
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">매출 · 운영 분석</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            {formatDateKo(data.range.startDate)} – {formatDateKo(data.range.endDate)} · 예약 {data.bookings}건 기준
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center rounded-lg border border-[var(--line)] bg-[var(--surface)] p-0.5">
            {RANGES.map((range) => (
              <Link
                key={range.days}
                href={`/app/analytics?days=${range.days}`}
                className={cn("h-7 rounded-md px-2.5 text-[11.5px] font-medium transition-colors", days === range.days ? "bg-[var(--ink)] text-[var(--surface)]" : "text-[var(--muted)] hover:text-[var(--ink)]")}
              >
                {range.label}
              </Link>
            ))}
          </div>
          <a
            href={`/api/export/analytics?days=${days}`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] bg-[var(--surface)] px-3 text-[12px] font-semibold text-[var(--ink)] hover:bg-[var(--surface-2)]"
          >
            <Download size={12} /> CSV
          </a>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-3 2xl:grid-cols-6">
        <Kpi label="매출" value={formatCompactCurrency(data.revenue)} delta={delta !== null ? { value: `${Math.abs(Math.round(delta))}%`, positive: delta >= 0 } : null} hint="방문 완료 기준" icon={<Wallet size={14} />} tone="brand" />
        <Kpi label="방문 완료" value={`${formatNumber(data.completed)}건`} hint={`전체 예약 ${data.bookings}건`} icon={<CalendarCheck size={14} />} />
        <Kpi label="객단가" value={formatCurrency(data.avgTicket)} hint="방문 1건 평균" icon={<TrendingUp size={14} />} />
        <Kpi label="노쇼율" value={formatPercent(data.noShowRate)} hint={`노쇼 ${data.noShow}건`} icon={<Users size={14} />} />
        <Kpi label="재방문율" value={formatPercent(data.revisitRate, 0)} hint="2회 이상 방문 고객" icon={<Repeat size={14} />} />
        <Kpi label="리드 전환율" value={formatPercent(data.conversionRate, 0)} hint={`신규 고객 ${data.newCustomers}명`} icon={<ChartColumn size={14} />} />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.55fr_1fr]">
        <Card>
          <CardHeader
            title="매출 추이"
            description={`${days}일 · ${formatCurrency(data.revenue)} (예약금 ${formatCurrency(data.depositCollected)})`}
            action={<Badge tone={delta !== null && delta >= 0 ? "success" : "neutral"}>{delta === null ? "비교 데이터 없음" : `전 기간 대비 ${delta >= 0 ? "+" : ""}${Math.round(delta)}%`}</Badge>}
          />
          <div className="px-3 pb-3 pt-4">
            <LineChart
              data={data.series.map((entry) => ({ label: entry.date.slice(5).replace("-", "/"), value: entry.revenue }))}
              height={230}
              valueFormatter={(value) => (value >= 10000 ? `${Math.round(value / 10000)}만` : String(Math.round(value)))}
            />
          </div>
        </Card>

        <Card>
          <CardHeader title="운영 인사이트" description="데이터에서 자동 추출" />
          <ul className="divide-y divide-[var(--line)]">
            {[
              topService ? `${topService.name}이(가) 매출의 ${Math.round((topService.revenue / (data.revenue || 1)) * 100)}%를 차지합니다.` : null,
              bestDay && bestDay.count > 0 ? `${weekdayKo(bestDay.weekday)}요일 매출이 가장 높습니다 (${formatCompactCurrency(bestDay.revenue)}).` : null,
              peakHour && peakHour.count > 0 ? `예약이 가장 몰리는 시간은 ${peakHour.hour}시입니다. 인력을 집중 배치해 보세요.` : null,
              data.noShowRate > 8 ? `노쇼율이 ${formatPercent(data.noShowRate)}로 높습니다. D-1 리마인더와 예약금을 활용하세요.` : `노쇼율 ${formatPercent(data.noShowRate)} — 안정적으로 관리되고 있습니다.`,
              `리드 전환율 ${formatPercent(data.conversionRate, 0)} · 파이프라인에서 미전환 리드를 확인해 보세요.`,
            ]
              .filter(Boolean)
              .map((insight, index) => (
                <li key={index} className="flex gap-2 px-4 py-2.5 text-[12px] leading-relaxed text-[var(--ink-soft)]">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--brand)]" />
                  {insight}
                </li>
              ))}
          </ul>
          <div className="border-t border-[var(--line)] px-4 py-2.5">
            <Link href="/app/crm" className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--brand)] hover:underline">
              CRM에서 전환 관리 <ArrowUpRight size={12} />
            </Link>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="예약 건수" description="일별 방문 완료" />
          <div className="px-3 py-4">
            <BarChart
              data={data.series.slice(-Math.min(days, 14)).map((entry) => ({ label: entry.date.slice(5).replace("-", "/"), value: entry.completed }))}
              height={170}
              valueFormatter={(value) => `${Math.round(value)}`}
            />
          </div>
        </Card>

        <Card>
          <CardHeader title="예약 채널" description="유입 경로 비중" />
          <div className="px-4 py-5">
            <Donut segments={channelSegments} centerValue={`${data.bookings}`} centerLabel="전체 예약" />
          </div>
        </Card>

        <Card>
          <CardHeader title="요일별 매출" description="방문 완료 기준" />
          <div className="space-y-2 px-4 py-4">
            {data.weekdayMix.map((entry) => {
              const max = Math.max(...data.weekdayMix.map((item) => item.revenue), 1);
              return (
                <div key={entry.weekday} className="flex items-center gap-2">
                  <span className="w-4 text-[11px] text-[var(--muted)]">{weekdayKo(entry.weekday)}</span>
                  <div className="h-4 flex-1 overflow-hidden rounded bg-[var(--surface-2)]">
                    <div className="h-full rounded bg-[var(--brand)]/85" style={{ width: `${(entry.revenue / max) * 100}%` }} />
                  </div>
                  <span className="w-14 text-right text-[10px] tabular-nums text-[var(--muted)]">{formatCompactCurrency(entry.revenue)}</span>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader title="서비스별 매출" description="방문 완료 기준 상위 6개" />
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left">
              <thead>
                <tr className="border-b border-[var(--line)] bg-[var(--surface-2)] text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                  <th className="px-4 py-2">서비스</th>
                  <th className="px-4 py-2 text-right">건수</th>
                  <th className="px-4 py-2 text-right">매출</th>
                  <th className="px-4 py-2 text-right">비중</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--line)]">
                {data.topServices.map((service) => (
                  <tr key={service.id} className="text-[12px]">
                    <td className="px-4 py-2.5 font-medium text-[var(--ink)]">{service.name}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-[var(--ink-soft)]">{service.count}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-[var(--ink)]">{formatCurrency(service.revenue)}</td>
                    <td className="px-4 py-2.5 text-right text-[var(--muted)]">{Math.round((service.revenue / (data.revenue || 1)) * 100)}%</td>
                  </tr>
                ))}
                {data.topServices.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-[12px] text-[var(--muted)]">
                      완료된 예약이 없습니다.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader title="담당자별 기여도" description="확정·완료 예약 기준" />
          <ul className="divide-y divide-[var(--line)]">
            {data.staffStats.map((stat) => (
              <li key={stat.id} className="px-4 py-2.5">
                <div className="flex items-center justify-between gap-2 text-[12px]">
                  <span className="inline-flex items-center gap-1.5 font-medium text-[var(--ink)]">
                    <span className="h-2 w-2 rounded-full" style={{ background: stat.color }} />
                    {stat.name}
                  </span>
                  <span className="tabular-nums text-[var(--ink)]">{formatCurrency(stat.revenue)}</span>
                </div>
                <div className="mt-1 flex items-center gap-2">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--surface-2)]">
                    <div className="h-full rounded-full" style={{ width: `${(stat.revenue / staffTotal) * 100}%`, background: stat.color }} />
                  </div>
                  <span className="w-20 text-right text-[10px] text-[var(--muted)]">{stat.count}건 · 노쇼 {stat.noShow}</span>
                </div>
              </li>
            ))}
            {data.staffStats.length === 0 ? <li className="px-4 py-6 text-center text-[12px] text-[var(--muted)]">데이터가 없습니다.</li> : null}
          </ul>
        </Card>
      </div>

      <Card>
        <CardHeader title="시간대별 예약 분포" description="예약 시작 시각 기준" />
        <div className="px-4 py-4">
          <HourHeatmap data={data.peakHours} />
        </div>
      </Card>
    </div>
  );
}
