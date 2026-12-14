import { Building2, CalendarClock, Code, CreditCard, MapPin, MessageSquare, Palette, Plus, Sparkles } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { addTenantAction } from "@/app/actions/tenant";
import { addHolidayAction, removeHolidayFormAction, updateBusinessHoursAction, updateTenantProfileAction } from "@/app/actions/settings";
import { ActionForm } from "@/components/action-form";
import { EmbedCode } from "@/components/copy-field";
import { Badge, Button, ButtonLink, Card, CardHeader, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { BUSINESS_TYPES, BUSINESS_TYPE_LABELS, ROLE_LABELS } from "@/lib/constants";
import { db } from "@/lib/db";
import { formatCurrency } from "@/lib/format";
import { formatDateKo, weekdayKo } from "@/lib/time";

export const metadata = { title: "매장 설정" };

const TABS = [
  { key: "profile", label: "매장 정보", icon: Building2 },
  { key: "hours", label: "영업시간 · 휴무", icon: CalendarClock },
  { key: "policy", label: "예약 · 결제 정책", icon: CreditCard },
  { key: "assistant", label: "AI 상담", icon: MessageSquare },
  { key: "widget", label: "위젯 · 임베드", icon: Code },
  { key: "workspace", label: "워크스페이스", icon: Palette },
];

export default async function SettingsPage({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string; created?: string }>;
}) {
  const params = await searchParams;
  const ctx = await requireAuth();
  if (ctx.role === "STAFF") redirect("/app/dashboard?denied=settings");
  const tab = TABS.some((item) => item.key === params.tab) ? (params.tab as string) : "profile";

  const [tenant, hours, holidays, faqs, memberships] = await Promise.all([
    db.tenant.findUniqueOrThrow({ where: { id: ctx.tenant.id } }),
    db.businessHour.findMany({ where: { tenantId: ctx.tenant.id }, orderBy: { weekday: "asc" } }),
    db.holiday.findMany({ where: { tenantId: ctx.tenant.id, date: { gte: new Date(Date.now() - 7 * 86400_000).toISOString().slice(0, 10) } }, orderBy: { date: "asc" } }),
    db.faq.count({ where: { tenantId: ctx.tenant.id, isActive: true } }),
    db.membership.count({ where: { tenantId: ctx.tenant.id } }),
  ]);

  const appUrl = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000";
  const bookingUrl = `${appUrl.replace(/\/$/, "")}/book/${tenant.slug}`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">매장 설정</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            {tenant.name} · {BUSINESS_TYPE_LABELS[tenant.businessType] ?? tenant.businessType} · 멤버 {memberships}명
          </p>
        </div>
        <ButtonLink href={`/book/${tenant.slug}`} target="_blank" size="sm" variant="secondary">
          공개 예약 페이지
        </ButtonLink>
      </div>

      {params.created ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-[12.5px] text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300">
          새 매장이 생성되어 해당 매장으로 전환했습니다. 예약 페이지가 <code className="rounded bg-white/60 px-1 dark:bg-black/20">/book/{tenant.slug}</code> 에 발급되었습니다.
        </div>
      ) : null}

      <div className="scrollbar-thin flex gap-1.5 overflow-x-auto pb-1">
        {TABS.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.key}
              href={`/app/settings?tab=${item.key}`}
              className={cn(
                "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg border px-2.5 text-[12px] font-medium transition-colors",
                tab === item.key ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-[var(--line)] bg-[var(--surface)] text-[var(--ink-soft)] hover:border-[var(--line-strong)]",
              )}
            >
              <Icon size={13} /> {item.label}
            </Link>
          );
        })}
      </div>

      {tab === "profile" ? (
        <div className="grid gap-4 xl:grid-cols-[1.5fr_1fr]">
          <Card>
            <CardHeader title="매장 기본 정보" description="예약 페이지와 알림톡에 그대로 노출됩니다." />
            <div className="p-5">
              <ActionForm action={updateTenantProfileAction} submitLabel="매장 정보 저장">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="name">매장 이름</Label>
                    <Input id="name" name="name" defaultValue={tenant.name} />
                  </div>
                  <div>
                    <Label htmlFor="phone">대표 전화</Label>
                    <Input id="phone" name="phone" defaultValue={tenant.phone} />
                  </div>
                </div>
                <div className="mt-3">
                  <Label htmlFor="tagline">한 줄 소개</Label>
                  <Input id="tagline" name="tagline" defaultValue={tenant.tagline ?? ""} placeholder="예: 1:1 맞춤 시술로 매일의 컨디션을" />
                </div>
                <div className="mt-3">
                  <Label htmlFor="description">매장 소개</Label>
                  <Textarea id="description" name="description" defaultValue={tenant.description ?? ""} className="min-h-[80px] text-[12.5px]" />
                </div>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="address">주소</Label>
                    <Input id="address" name="address" defaultValue={tenant.address} />
                  </div>
                  <div>
                    <Label htmlFor="addressDetail">상세 주소</Label>
                    <Input id="addressDetail" name="addressDetail" defaultValue={tenant.addressDetail ?? ""} placeholder="2층 201호" />
                  </div>
                </div>
                <div className="mt-3">
                  <Label htmlFor="mapUrl">지도 링크</Label>
                  <Input id="mapUrl" name="mapUrl" defaultValue={tenant.mapUrl ?? ""} placeholder="https://map.naver.com/..." />
                </div>
                <input type="hidden" name="depositEnabled" value={tenant.depositEnabled ? "on" : ""} />
                <input type="hidden" name="depositAmount" value={tenant.depositAmount} />
                <input type="hidden" name="leadTimeHours" value={tenant.leadTimeHours} />
                <input type="hidden" name="bookingWindowDays" value={tenant.bookingWindowDays} />
                <input type="hidden" name="slotIntervalMin" value={tenant.slotIntervalMin} />
                <input type="hidden" name="brandColor" value={tenant.brandColor} />
                <input type="hidden" name="assistantName" value={tenant.assistantName} />
                <input type="hidden" name="assistantTone" value={tenant.assistantTone} />
                <input type="hidden" name="parkingInfo" value={tenant.parkingInfo ?? ""} />
                <input type="hidden" name="directions" value={tenant.directions ?? ""} />
                <input type="hidden" name="prepNotice" value={tenant.prepNotice ?? ""} />
                <input type="hidden" name="aftercareNotice" value={tenant.aftercareNotice ?? ""} />
                <input type="hidden" name="cancellationPolicy" value={tenant.cancellationPolicy ?? ""} />
                <input type="hidden" name="latePolicy" value={tenant.latePolicy ?? ""} />
                <input type="hidden" name="afterHoursMessage" value={tenant.afterHoursMessage ?? ""} />
                <input type="hidden" name="handoffPhone" value={tenant.handoffPhone ?? ""} />
              </ActionForm>
            </div>
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader title="예약 페이지 주소" description="고객이 접근하는 공개 URL" />
              <div className="space-y-2 p-5">
                <p className="rounded-lg border border-[var(--line)] bg-[var(--surface-2)] px-3 py-2 font-mono text-[11.5px] text-[var(--ink-soft)] break-all">{bookingUrl}</p>
                <div className="flex gap-2">
                  <ButtonLink href={`/book/${tenant.slug}`} target="_blank" size="sm" variant="secondary">
                    열어보기
                  </ButtonLink>
                  <Link href="/app/settings?tab=widget" className="inline-flex h-8 items-center rounded-lg px-2 text-[12px] font-medium text-[var(--brand)] hover:underline">
                    임베드 코드
                  </Link>
                </div>
              </div>
            </Card>

            <Card>
              <CardHeader title="현재 플랜" description="ReserveFlow Pro (체험)" />
              <div className="space-y-2 p-5">
                <div className="flex items-center justify-between text-[12.5px]">
                  <span className="text-[var(--muted)]">월 요금</span>
                  <span className="font-semibold text-[var(--ink)]">{formatCurrency(89000)}</span>
                </div>
                <div className="flex items-center justify-between text-[12.5px]">
                  <span className="text-[var(--muted)]">예약금 수수료</span>
                  <span className="font-semibold text-[var(--ink)]">0%</span>
                </div>
                <div className="flex items-center justify-between text-[12.5px]">
                  <span className="text-[var(--muted)]">포함</span>
                  <span className="text-[var(--ink-soft)]">담당자 무제한 · AI 상담 · 알림톡</span>
                </div>
                <Badge tone="success">결제 없이 체험 중</Badge>
              </div>
            </Card>

            <Card>
              <CardHeader title="브랜드 컬러" description="예약 페이지 강조 색상" />
              <div className="p-5">
                <ActionForm action={updateTenantProfileAction} submitLabel="컬러 저장" compact>
                  <input type="hidden" name="name" value={tenant.name} />
                  <input type="hidden" name="phone" value={tenant.phone} />
                  <input type="hidden" name="address" value={tenant.address} />
                  <input type="hidden" name="addressDetail" value={tenant.addressDetail ?? ""} />
                  <input type="hidden" name="tagline" value={tenant.tagline ?? ""} />
                  <input type="hidden" name="description" value={tenant.description ?? ""} />
                  <input type="hidden" name="mapUrl" value={tenant.mapUrl ?? ""} />
                  <input type="hidden" name="depositEnabled" value={tenant.depositEnabled ? "on" : ""} />
                  <input type="hidden" name="depositAmount" value={tenant.depositAmount} />
                  <input type="hidden" name="leadTimeHours" value={tenant.leadTimeHours} />
                  <input type="hidden" name="bookingWindowDays" value={tenant.bookingWindowDays} />
                  <input type="hidden" name="slotIntervalMin" value={tenant.slotIntervalMin} />
                  <input type="hidden" name="assistantName" value={tenant.assistantName} />
                  <input type="hidden" name="assistantTone" value={tenant.assistantTone} />
                  <input type="hidden" name="parkingInfo" value={tenant.parkingInfo ?? ""} />
                  <input type="hidden" name="directions" value={tenant.directions ?? ""} />
                  <input type="hidden" name="prepNotice" value={tenant.prepNotice ?? ""} />
                  <input type="hidden" name="aftercareNotice" value={tenant.aftercareNotice ?? ""} />
                  <input type="hidden" name="cancellationPolicy" value={tenant.cancellationPolicy ?? ""} />
                  <input type="hidden" name="latePolicy" value={tenant.latePolicy ?? ""} />
                  <input type="hidden" name="afterHoursMessage" value={tenant.afterHoursMessage ?? ""} />
                  <input type="hidden" name="handoffPhone" value={tenant.handoffPhone ?? ""} />
                  <div className="flex items-center gap-2">
                    <input type="color" name="brandColor" defaultValue={tenant.brandColor} className="h-9 w-14 cursor-pointer rounded-lg border border-[var(--line)] bg-transparent p-0.5" />
                    <span className="font-mono text-[12px] text-[var(--muted)]">{tenant.brandColor}</span>
                  </div>
                </ActionForm>
              </div>
            </Card>
          </div>
        </div>
      ) : null}

      {tab === "hours" ? (
        <div className="grid gap-4 xl:grid-cols-[1.5fr_1fr]">
          <Card>
            <CardHeader title="정기 영업시간" description="예약 가능 시간 계산의 기준이 됩니다." />
            <div className="p-5">
              <ActionForm action={updateBusinessHoursAction} submitLabel="영업시간 저장">
                <div className="space-y-2">
                  <div className="grid grid-cols-[40px_1fr_1fr_1fr_1fr_60px] items-center gap-2 text-[10px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                    <span>요일</span>
                    <span>오픈</span>
                    <span>마감</span>
                    <span>휴게 시작</span>
                    <span>휴게 종료</span>
                    <span>휴무</span>
                  </div>
                  {[1, 2, 3, 4, 5, 6, 0].map((weekday) => {
                    const row = hours.find((hour) => hour.weekday === weekday);
                    return (
                      <div key={weekday} className="grid grid-cols-[40px_1fr_1fr_1fr_1fr_60px] items-center gap-2">
                        <span className="text-[12px] font-medium text-[var(--ink-soft)]">{weekdayKo(weekday)}</span>
                        <Input type="time" name={`open-${weekday}`} defaultValue={row?.openTime ?? "10:00"} className="h-8 text-[12px]" />
                        <Input type="time" name={`close-${weekday}`} defaultValue={row?.closeTime ?? "19:00"} className="h-8 text-[12px]" />
                        <Input type="time" name={`breakStart-${weekday}`} defaultValue={row?.breakStart ?? ""} className="h-8 text-[12px]" />
                        <Input type="time" name={`breakEnd-${weekday}`} defaultValue={row?.breakEnd ?? ""} className="h-8 text-[12px]" />
                        <label className="flex items-center justify-center">
                          <input type="checkbox" name={`closed-${weekday}`} defaultChecked={row?.isClosed ?? weekday === 0} className="h-4 w-4 rounded" />
                        </label>
                      </div>
                    );
                  })}
                </div>
              </ActionForm>
            </div>
          </Card>

          <Card>
            <CardHeader title="임시 휴무일" description="해당 날짜는 예약이 자동 차단됩니다." icon={<CalendarClock size={15} />} />
            <div className="p-5">
              <ActionForm action={addHolidayAction} submitLabel="휴무일 추가" compact>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label htmlFor="holiday-date">날짜</Label>
                    <Input id="holiday-date" name="date" type="date" required />
                  </div>
                  <div>
                    <Label htmlFor="holiday-reason">사유</Label>
                    <Input id="holiday-reason" name="reason" placeholder="창립기념일 휴무" />
                  </div>
                </div>
              </ActionForm>

              <ul className="mt-4 divide-y divide-[var(--line)] rounded-lg border border-[var(--line)]">
                {holidays.map((holiday) => (
                  <li key={holiday.id} className="flex items-center justify-between gap-2 px-3 py-2">
                    <div>
                      <p className="text-[12px] font-medium text-[var(--ink)]">{formatDateKo(holiday.date)}</p>
                      <p className="text-[10.5px] text-[var(--muted)]">{holiday.reason}</p>
                    </div>
                    <form action={removeHolidayFormAction}>
                      <input type="hidden" name="holidayId" value={holiday.id} />
                      <button type="submit" className="text-[11px] text-[var(--muted)] hover:text-rose-600">
                        삭제
                      </button>
                    </form>
                  </li>
                ))}
                {holidays.length === 0 ? <li className="px-3 py-5 text-center text-[11.5px] text-[var(--muted)]">등록된 휴무일이 없습니다.</li> : null}
              </ul>
            </div>
          </Card>
        </div>
      ) : null}

      {tab === "policy" ? (
        <div className="grid gap-4 xl:grid-cols-2">
          <Card>
            <CardHeader title="예약 규칙" description="잔여 시간과 예약 가능 범위를 제어합니다" />
            <div className="p-5">
              <ActionForm action={updateTenantProfileAction} submitLabel="예약 규칙 저장">
                <input type="hidden" name="name" value={tenant.name} />
                <input type="hidden" name="phone" value={tenant.phone} />
                <input type="hidden" name="address" value={tenant.address} />
                <input type="hidden" name="addressDetail" value={tenant.addressDetail ?? ""} />
                <input type="hidden" name="tagline" value={tenant.tagline ?? ""} />
                <input type="hidden" name="description" value={tenant.description ?? ""} />
                <input type="hidden" name="mapUrl" value={tenant.mapUrl ?? ""} />
                <input type="hidden" name="brandColor" value={tenant.brandColor} />
                <input type="hidden" name="assistantName" value={tenant.assistantName} />
                <input type="hidden" name="assistantTone" value={tenant.assistantTone} />
                <input type="hidden" name="afterHoursMessage" value={tenant.afterHoursMessage ?? ""} />
                <input type="hidden" name="handoffPhone" value={tenant.handoffPhone ?? ""} />
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="leadTimeHours">최소 예약 간격(시간 전)</Label>
                    <Input id="leadTimeHours" name="leadTimeHours" type="number" min={0} max={72} defaultValue={tenant.leadTimeHours} />
                  </div>
                  <div>
                    <Label htmlFor="bookingWindowDays">예약 오픈 기간(일)</Label>
                    <Input id="bookingWindowDays" name="bookingWindowDays" type="number" min={1} max={120} defaultValue={tenant.bookingWindowDays} />
                  </div>
                  <div>
                    <Label htmlFor="slotIntervalMin">시간 단위(분)</Label>
                    <Select id="slotIntervalMin" name="slotIntervalMin" defaultValue={String(tenant.slotIntervalMin)}>
                      {[10, 15, 20, 30, 60].map((value) => (
                        <option key={value} value={value}>
                          {value}분
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <Label htmlFor="depositAmount">예약금(원)</Label>
                    <Input id="depositAmount" name="depositAmount" defaultValue={tenant.depositAmount} inputMode="numeric" />
                  </div>
                </div>

                <label className="mt-3 flex items-center gap-2 text-[12px] text-[var(--ink-soft)]">
                  <input type="checkbox" name="depositEnabled" defaultChecked={tenant.depositEnabled} className="h-4 w-4 rounded" /> 예약금 결제 사용 (예약 확정 전 결제)
                </label>

                <div className="mt-3">
                  <Label htmlFor="cancellationPolicy">취소 · 환불 규정</Label>
                  <Textarea id="cancellationPolicy" name="cancellationPolicy" defaultValue={tenant.cancellationPolicy ?? ""} className="min-h-[70px] text-[12px]" />
                </div>
                <div className="mt-3">
                  <Label htmlFor="latePolicy">지각 규정</Label>
                  <Textarea id="latePolicy" name="latePolicy" defaultValue={tenant.latePolicy ?? ""} className="min-h-[56px] text-[12px]" />
                </div>
                <input type="hidden" name="parkingInfo" value={tenant.parkingInfo ?? ""} />
                <input type="hidden" name="directions" value={tenant.directions ?? ""} />
                <input type="hidden" name="prepNotice" value={tenant.prepNotice ?? ""} />
                <input type="hidden" name="aftercareNotice" value={tenant.aftercareNotice ?? ""} />
              </ActionForm>
            </div>
          </Card>

          <Card>
            <CardHeader title="오시는 길 · 방문 안내" description="AI 상담과 예약 확인 문자에 사용됩니다." icon={<MapPin size={15} />} />
            <div className="p-5">
              <ActionForm action={updateTenantProfileAction} submitLabel="안내 저장">
                <input type="hidden" name="name" value={tenant.name} />
                <input type="hidden" name="phone" value={tenant.phone} />
                <input type="hidden" name="address" value={tenant.address} />
                <input type="hidden" name="addressDetail" value={tenant.addressDetail ?? ""} />
                <input type="hidden" name="tagline" value={tenant.tagline ?? ""} />
                <input type="hidden" name="description" value={tenant.description ?? ""} />
                <input type="hidden" name="mapUrl" value={tenant.mapUrl ?? ""} />
                <input type="hidden" name="depositEnabled" value={tenant.depositEnabled ? "on" : ""} />
                <input type="hidden" name="depositAmount" value={tenant.depositAmount} />
                <input type="hidden" name="leadTimeHours" value={tenant.leadTimeHours} />
                <input type="hidden" name="bookingWindowDays" value={tenant.bookingWindowDays} />
                <input type="hidden" name="slotIntervalMin" value={tenant.slotIntervalMin} />
                <input type="hidden" name="brandColor" value={tenant.brandColor} />
                <input type="hidden" name="assistantName" value={tenant.assistantName} />
                <input type="hidden" name="assistantTone" value={tenant.assistantTone} />
                <input type="hidden" name="afterHoursMessage" value={tenant.afterHoursMessage ?? ""} />
                <input type="hidden" name="handoffPhone" value={tenant.handoffPhone ?? ""} />
                <input type="hidden" name="cancellationPolicy" value={tenant.cancellationPolicy ?? ""} />
                <input type="hidden" name="latePolicy" value={tenant.latePolicy ?? ""} />
                <div>
                  <Label htmlFor="parkingInfo">주차 안내</Label>
                  <Textarea id="parkingInfo" name="parkingInfo" defaultValue={tenant.parkingInfo ?? ""} className="min-h-[56px] text-[12px]" />
                </div>
                <div className="mt-3">
                  <Label htmlFor="directions">오시는 길</Label>
                  <Textarea id="directions" name="directions" defaultValue={tenant.directions ?? ""} className="min-h-[56px] text-[12px]" />
                </div>
                <div className="mt-3">
                  <Label htmlFor="prepNotice">방문 전 준비사항</Label>
                  <Textarea id="prepNotice" name="prepNotice" defaultValue={tenant.prepNotice ?? ""} className="min-h-[56px] text-[12px]" />
                </div>
                <div className="mt-3">
                  <Label htmlFor="aftercareNotice">시술 후 관리 안내</Label>
                  <Textarea id="aftercareNotice" name="aftercareNotice" defaultValue={tenant.aftercareNotice ?? ""} className="min-h-[56px] text-[12px]" />
                </div>
              </ActionForm>
            </div>
          </Card>
        </div>
      ) : null}

      {tab === "assistant" ? (
        <div className="grid gap-4 xl:grid-cols-[1.4fr_1fr]">
          <Card>
            <CardHeader title="AI 상담 봇 설정" description="이름·말투·영업시간 외 응대를 설정합니다." icon={<Sparkles size={15} />} />
            <div className="p-5">
              <ActionForm action={updateTenantProfileAction} submitLabel="AI 설정 저장">
                <input type="hidden" name="name" value={tenant.name} />
                <input type="hidden" name="phone" value={tenant.phone} />
                <input type="hidden" name="address" value={tenant.address} />
                <input type="hidden" name="addressDetail" value={tenant.addressDetail ?? ""} />
                <input type="hidden" name="tagline" value={tenant.tagline ?? ""} />
                <input type="hidden" name="description" value={tenant.description ?? ""} />
                <input type="hidden" name="mapUrl" value={tenant.mapUrl ?? ""} />
                <input type="hidden" name="depositEnabled" value={tenant.depositEnabled ? "on" : ""} />
                <input type="hidden" name="depositAmount" value={tenant.depositAmount} />
                <input type="hidden" name="leadTimeHours" value={tenant.leadTimeHours} />
                <input type="hidden" name="bookingWindowDays" value={tenant.bookingWindowDays} />
                <input type="hidden" name="slotIntervalMin" value={tenant.slotIntervalMin} />
                <input type="hidden" name="brandColor" value={tenant.brandColor} />
                <input type="hidden" name="parkingInfo" value={tenant.parkingInfo ?? ""} />
                <input type="hidden" name="directions" value={tenant.directions ?? ""} />
                <input type="hidden" name="prepNotice" value={tenant.prepNotice ?? ""} />
                <input type="hidden" name="aftercareNotice" value={tenant.aftercareNotice ?? ""} />
                <input type="hidden" name="cancellationPolicy" value={tenant.cancellationPolicy ?? ""} />
                <input type="hidden" name="latePolicy" value={tenant.latePolicy ?? ""} />
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="assistantName">상담 봇 이름</Label>
                    <Input id="assistantName" name="assistantName" defaultValue={tenant.assistantName} />
                  </div>
                  <div>
                    <Label htmlFor="assistantTone">말투</Label>
                    <Select id="assistantTone" name="assistantTone" defaultValue={tenant.assistantTone}>
                      <option value="FRIENDLY">친근하게</option>
                      <option value="PROFESSIONAL">정중하고 전문적으로</option>
                      <option value="CONCISE">간결하게</option>
                    </Select>
                  </div>
                </div>
                <div className="mt-3">
                  <Label htmlFor="afterHoursMessage" hint="{{reason}} 사용 가능">
                    영업시간 외 자동 안내
                  </Label>
                  <Textarea id="afterHoursMessage" name="afterHoursMessage" defaultValue={tenant.afterHoursMessage ?? ""} className="min-h-[80px] text-[12px]" />
                </div>
                <div className="mt-3">
                  <Label htmlFor="handoffPhone">상담원 연결 번호</Label>
                  <Input id="handoffPhone" name="handoffPhone" defaultValue={tenant.handoffPhone ?? ""} placeholder="010-0000-0000" />
                </div>
              </ActionForm>
            </div>
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader title="지식베이스" description={`활성 FAQ ${faqs}건`} />
              <div className="p-5">
                <p className="text-[12px] leading-relaxed text-[var(--muted)]">자주 받는 질문과 답변을 등록하면 AI가 근거로 사용합니다. 가격은 서비스 메뉴에서 자동 반영됩니다.</p>
                <ButtonLink href="/app/assistant?tab=knowledge" size="sm" className="mt-3" variant="secondary">
                  FAQ 관리
                </ButtonLink>
              </div>
            </Card>
            <Card>
              <CardHeader title="상담 시뮬레이터" description="고객 시점에서 응답 확인" />
              <div className="p-5">
                <ButtonLink href="/app/assistant?tab=test" size="sm" variant="secondary">
                  테스트 대화 열기
                </ButtonLink>
                <p className="mt-2 text-[11px] leading-relaxed text-[var(--muted)]">OPENAI_API_KEY를 설정하면 같은 지식베이스를 근거로 LLM이 답변하고, 실패 시 규칙 엔진으로 자동 폴백합니다.</p>
              </div>
            </Card>
          </div>
        </div>
      ) : null}

      {tab === "widget" ? (
        <div className="grid gap-4 xl:grid-cols-[1.15fr_1fr]">
          <Card>
            <CardHeader title="임베드 코드" description="홈페이지·블로그에 예약 위젯을 붙이세요." icon={<Code size={15} />} />
            <div className="p-5">
              <EmbedCode url={bookingUrl} storeName={tenant.name} />
            </div>
          </Card>
          <Card>
            <CardHeader title="실시간 미리보기" description="실제 고객이 보는 화면" />
            <div className="bg-[var(--surface-2)] p-3">
              <iframe
                src={`/book/${tenant.slug}?embed=1`}
                title="예약 위젯 미리보기"
                className="h-[620px] w-full rounded-xl border border-[var(--line)] bg-[var(--surface)]"
              />
            </div>
          </Card>
        </div>
      ) : null}

      {tab === "workspace" ? (
        <div className="grid gap-4 xl:grid-cols-[1.3fr_1fr]">
          <Card>
            <CardHeader title="워크스페이스" description="계정 · 소속 매장" icon={<Palette size={15} />} />
            <div className="divide-y divide-[var(--line)]">
              <div className="px-5 py-3">
                <p className="text-[11px] text-[var(--muted)]">로그인 계정</p>
                <p className="text-[13px] font-medium text-[var(--ink)]">
                  {ctx.user.name} · {ctx.user.email}
                </p>
                <p className="mt-0.5 text-[11px] text-[var(--muted)]">현재 권한: {ROLE_LABELS[ctx.role]} · 멤버 {memberships}명</p>
              </div>
              <div className="px-5 py-3">
                <p className="text-[11px] text-[var(--muted)]">소속 매장</p>
                <ul className="mt-1 space-y-1.5">
                  {ctx.tenants.map((item) => (
                    <li key={item.id} className="flex items-center justify-between gap-2">
                      <span className="text-[12.5px] text-[var(--ink)]">
                        {item.name} <span className="text-[10.5px] text-[var(--muted)]">/book/{item.slug}</span>
                      </span>
                      {item.id === ctx.tenant.id ? <Badge tone="brand">현재</Badge> : <span className="text-[10.5px] text-[var(--muted)]">{ROLE_LABELS[item.role]}</span>}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="px-5 py-3">
                <p className="text-[11px] text-[var(--muted)]">데이터 내보내기</p>
                <div className="mt-1 flex gap-2">
                  <a href="/api/export/bookings?range=all" className="text-[12px] font-medium text-[var(--brand)] hover:underline">
                    예약 CSV
                  </a>
                  <a href="/api/export/customers" className="text-[12px] font-medium text-[var(--brand)] hover:underline">
                    고객 CSV
                  </a>
                </div>
              </div>
            </div>
          </Card>

          <Card>
            <CardHeader title="새 매장 추가" description="같은 계정으로 여러 매장을 운영할 수 있습니다." icon={<Plus size={15} />} />
            <div className="p-5">
              <ActionForm action={async (formData): Promise<{ ok: boolean; error?: string; message?: string }> => {
                  const result = await addTenantAction(null, formData);
                  return result && "error" in result && result.error ? { ok: false, error: result.error } : { ok: true };
                }} submitLabel="매장 만들기">
                <div>
                  <Label htmlFor="storeName">매장 이름</Label>
                  <Input id="storeName" name="storeName" placeholder="살롱 뮤즈 강남점" required />
                </div>
                <div className="mt-3">
                  <Label htmlFor="businessType">업종</Label>
                  <Select id="businessType" name="businessType" defaultValue="BEAUTY">
                    {BUSINESS_TYPES.map((type) => (
                      <option key={type.value} value={type.value}>
                        {type.label}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <div>
                    <Label htmlFor="new-phone">연락처</Label>
                    <Input id="new-phone" name="phone" placeholder="02-555-0000" required />
                  </div>
                  <div>
                    <Label htmlFor="new-address">주소</Label>
                    <Input id="new-address" name="address" placeholder="서울 강남구 ..." required />
                  </div>
                </div>
                <p className="mt-2 text-[11px] leading-relaxed text-[var(--muted)]">업종별 서비스·영업시간·FAQ 프리셋이 자동 생성되고, 생성 후 해당 매장으로 전환됩니다.</p>
              </ActionForm>
            </div>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
