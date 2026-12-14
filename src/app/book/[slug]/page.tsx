import { ArrowUpRight, Clock, MapPin, MessageCircle, Phone, Search, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";

import { BookingWizard } from "@/components/booking/booking-wizard";
import { ChatWidget } from "@/components/booking/chat-widget";
import { db } from "@/lib/db";
import { isOpenAt } from "@/lib/notifications";
import { starterSuggestions } from "@/lib/chat-engine";
import { todayKey, weekdayKo } from "@/lib/time";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const tenant = await db.tenant.findUnique({ where: { slug }, select: { name: true, tagline: true } });
  return {
    title: tenant ? `${tenant.name} 예약` : "예약",
    description: tenant?.tagline ?? "온라인 예약",
  };
}

export default async function BookingPortalPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ embed?: string; service?: string }>;
}) {
  const [{ slug }, query] = await Promise.all([params, searchParams]);
  const embed = query.embed === "1";

  const tenant = await db.tenant.findUnique({
    where: { slug },
    include: {
      serviceCategories: { orderBy: { sortOrder: "asc" } },
      services: { where: { isActive: true }, include: { category: true }, orderBy: [{ sortOrder: "asc" }, { price: "asc" }] },
      staff: { where: { isActive: true }, include: { services: true }, orderBy: { sortOrder: "asc" } },
      businessHours: { orderBy: { weekday: "asc" } },
      faqs: { where: { isActive: true }, orderBy: [{ sortOrder: "asc" }] },
      bookingQuestions: { orderBy: { sortOrder: "asc" } },
      holidays: { where: { date: { gte: todayKey() } } },
    },
  });

  if (!tenant || tenant.services.length === 0) notFound();

  const openState = await isOpenAt(tenant.id, new Date());
  const categories = tenant.serviceCategories.map((category) => ({ id: category.id, name: category.name }));
  const hasUncategorized = tenant.services.some((service) => !service.categoryId || !tenant.serviceCategories.some((category) => category.id === service.categoryId));
  if (hasUncategorized) categories.push({ id: "", name: "기타" });

  const services = tenant.services.map((service) => ({
    id: service.id,
    name: service.name,
    description: service.description,
    price: service.price,
    durationMin: service.durationMin,
    categoryId: service.categoryId && tenant.serviceCategories.some((category) => category.id === service.categoryId) ? service.categoryId : "",
    categoryName: service.category?.name ?? "기타",
    depositRequired: service.depositRequired,
  }));

  const staff = tenant.staff.map((member) => ({
    id: member.id,
    name: member.name,
    title: member.title,
    color: member.color,
    serviceIds: member.services.map((service) => service.serviceId),
  }));

  const questions = tenant.bookingQuestions.map((question) => ({
    id: question.id,
    label: question.label,
    type: question.type,
    options: question.options,
    required: question.required,
  }));

  const wizard = (
    <BookingWizard
      tenant={{
        slug: tenant.slug,
        name: tenant.name,
        brandColor: tenant.brandColor,
        depositEnabled: tenant.depositEnabled,
        depositAmount: tenant.depositAmount,
        cancellationPolicy: tenant.cancellationPolicy,
        phone: tenant.phone,
      }}
      services={services}
      categories={categories}
      staff={staff}
      questions={questions}
      today={todayKey()}
      embed={embed}
    />
  );

  const chat = (
    <ChatWidget
      tenantSlug={tenant.slug}
      tenantName={tenant.name}
      assistantName={tenant.assistantName}
      brandColor={tenant.brandColor}
      starters={starterSuggestions(tenant.businessType)}
    />
  );

  if (embed) {
    return (
      <div className="min-h-dvh bg-[var(--bg)] px-2 py-2 sm:px-3 sm:py-3">
        <div className="mx-auto max-w-[560px]">
          <div className="mb-2 flex items-center justify-between px-1">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg text-white" style={{ background: tenant.brandColor }}>
                {tenant.name.slice(0, 1)}
              </span>
              <div>
                <p className="text-[12.5px] font-semibold text-[var(--ink)]">{tenant.name}</p>
                <p className="text-[10px] text-[var(--muted)]">{openState.open ? "영업 중 · 실시간 예약" : openState.reason ?? "영업시간 외"}</p>
              </div>
            </div>
            <Link href={`/book/lookup?tenant=${tenant.slug}`} className="text-[10.5px] text-[var(--brand)] hover:underline">
              예약 조회
            </Link>
          </div>
          {wizard}
          <p className="mt-2 text-center text-[9.5px] text-[var(--muted)]">ReserveFlow AI로 예약 · 24시간 AI 상담</p>
        </div>
        {chat}
      </div>
    );
  }

  return (
    <div className="min-h-dvh bg-[var(--bg)]">
      <header className="border-b border-[var(--line)] bg-[var(--surface)]">
        <div className="mx-auto flex h-14 max-w-[1120px] items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg text-[13px] font-bold text-white" style={{ background: tenant.brandColor }}>
              {tenant.name.slice(0, 1)}
            </span>
            <div>
              <p className="text-[14px] font-bold tracking-[-0.02em] text-[var(--ink)]">{tenant.name}</p>
              <p className="text-[10px] text-[var(--muted)]">{tenant.tagline ?? "온라인 예약"}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <a href={`tel:${tenant.phone}`} className="hidden h-8 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] px-2.5 text-[11.5px] font-medium text-[var(--ink-soft)] sm:inline-flex">
              <Phone size={12} /> {tenant.phone}
            </a>
            <Link href={`/book/lookup?tenant=${tenant.slug}`} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] px-2.5 text-[11.5px] font-medium text-[var(--ink-soft)]">
              <Search size={12} /> 예약 조회
            </Link>
            <Link href={`/book/${tenant.slug}`} className="hidden h-8 items-center gap-1 rounded-lg bg-[var(--ink)] px-2.5 text-[11.5px] font-semibold text-[var(--surface)] sm:inline-flex">
              예약하기 <ArrowUpRight size={11} />
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1120px] px-4 pb-16 pt-6 sm:px-6">
        <div className="mb-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between sm:gap-3">
          <div className="w-full min-w-0 sm:flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-[10.5px] font-medium text-[var(--ink-soft)]">
                <span className={`h-1.5 w-1.5 rounded-full ${openState.open ? "animate-pulse-dot bg-emerald-500" : "bg-slate-400"}`} />
                {openState.open ? "지금 예약 가능" : openState.reason ?? "영업시간 외 · 예약은 24시간 접수"}
              </span>
              {tenant.depositEnabled ? (
                <span className="hidden items-center gap-1 rounded-full border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1 text-[10.5px] text-[var(--muted)] sm:inline-flex">
                  <ShieldCheck size={11} /> 예약금 {tenant.depositAmount.toLocaleString("ko-KR")}원 · 방문 시 차감
                </span>
              ) : null}
            </div>
            <h1 className="mt-2.5 text-[22px] font-bold leading-[1.28] tracking-[-0.035em] text-[var(--ink)] sm:text-[29px]">{tenant.tagline ?? "지금 예약하세요"}</h1>
            <p className="mt-1 max-w-xl text-[12.5px] leading-relaxed text-[var(--muted)]">{tenant.description ?? `${tenant.name}에서 온라인으로 간편하게 예약하세요.`}</p>
          </div>
          <div className="flex flex-col gap-1 text-[11.5px] text-[var(--muted)] sm:items-end">
            <span className="inline-flex items-center gap-1.5">
              <MapPin size={12} /> {tenant.address} {tenant.addressDetail ?? ""}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Clock size={12} /> 오늘 {openState.open ? "영업 중" : "영업 종료"} · {tenant.businessHours.find((hour) => hour.weekday === new Date().getDay())?.openTime ?? "10:00"}–
              {tenant.businessHours.find((hour) => hour.weekday === new Date().getDay())?.closeTime ?? "19:00"}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MessageCircle size={12} /> AI 상담 24시간 · {tenant.assistantName}
            </span>
          </div>
        </div>

        {wizard}

        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
            <p className="flex items-center gap-1.5 text-[11.5px] font-semibold text-[var(--ink)]">
              <Clock size={13} className="text-[var(--muted)]" /> 영업시간
            </p>
            <ul className="mt-2 space-y-1 text-[11px]">
              {[1, 2, 3, 4, 5, 6, 0].map((weekday) => {
                const row = tenant.businessHours.find((hour) => hour.weekday === weekday);
                return (
                  <li key={weekday} className="flex justify-between text-[var(--muted)]">
                    <span>{weekdayKo(weekday)}요일</span>
                    <span className={row?.isClosed ? "text-rose-500" : "tabular-nums text-[var(--ink-soft)]"}>
                      {row?.isClosed || !row ? "휴무" : `${row.openTime}–${row.closeTime}`}
                    </span>
                  </li>
                );
              })}
            </ul>
            {tenant.holidays.length > 0 ? (
              <p className="mt-2 border-t border-[var(--line)] pt-2 text-[10px] text-[var(--muted)]">
                임시휴무: {tenant.holidays.slice(0, 2).map((holiday) => `${holiday.date.slice(5)} ${holiday.reason}`).join(" · ")}
              </p>
            ) : null}
          </div>

          <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
            <p className="flex items-center gap-1.5 text-[11.5px] font-semibold text-[var(--ink)]">
              <MapPin size={13} className="text-[var(--muted)]" /> 오시는 길
            </p>
            <p className="mt-2 text-[11.5px] leading-relaxed text-[var(--muted)]">{tenant.directions ?? tenant.address}</p>
            {tenant.parkingInfo ? <p className="mt-1 text-[10.5px] leading-relaxed text-[var(--muted)]">주차 · {tenant.parkingInfo}</p> : null}
            {tenant.mapUrl ? (
              <a href={tenant.mapUrl} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-[var(--brand)] hover:underline">
                지도에서 보기 <ArrowUpRight size={10} />
              </a>
            ) : null}
          </div>

          <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
            <p className="flex items-center gap-1.5 text-[11.5px] font-semibold text-[var(--ink)]">
              <Sparkles size={13} className="text-[var(--muted)]" /> 예약 안내
            </p>
            <p className="mt-2 text-[11px] leading-relaxed text-[var(--muted)]">{tenant.cancellationPolicy}</p>
            <p className="mt-1 text-[10.5px] leading-relaxed text-[var(--muted)]">{tenant.prepNotice}</p>
            <Link href={`/book/lookup?tenant=${tenant.slug}`} className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-[var(--brand)] hover:underline">
              예약 조회 · 변경 · 취소
            </Link>
          </div>
        </div>

        {tenant.faqs.length > 0 ? (
          <section className="mt-6">
            <h2 className="text-[14px] font-bold tracking-[-0.02em] text-[var(--ink)]">자주 묻는 질문</h2>
            <div className="mt-2 divide-y divide-[var(--line)] overflow-hidden rounded-xl border border-[var(--line)] bg-[var(--surface)]">
              {tenant.faqs.map((faq) => (
                <details key={faq.id} className="group px-4 py-3">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-[12.5px] font-medium text-[var(--ink)]">
                    {faq.question}
                    <span className="text-[var(--muted)] transition-transform group-open:rotate-45">+</span>
                  </summary>
                  <p className="mt-2 text-[12px] leading-relaxed text-[var(--muted)]">{faq.answer}</p>
                </details>
              ))}
            </div>
          </section>
        ) : null}
      </main>

      <footer className="border-t border-[var(--line)] bg-[var(--surface)] py-6">
        <div className="mx-auto flex max-w-[1120px] flex-wrap items-center justify-between gap-2 px-4 text-[11px] text-[var(--muted)] sm:px-6">
          <p>
            {tenant.name} · {tenant.address} · {tenant.phone}
          </p>
          <p className="flex items-center gap-1">
            <Sparkles size={10} /> ReserveFlow AI로 운영되는 예약 페이지
          </p>
        </div>
      </footer>

      {chat}
    </div>
  );
}
