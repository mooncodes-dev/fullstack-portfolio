import { CalendarDays, CalendarPlus, Check, Clock, MapPin, Phone, Sparkles, Ticket } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ChatWidget } from "@/components/booking/chat-widget";
import { db } from "@/lib/db";
import { starterSuggestions } from "@/lib/chat-engine";
import { formatCurrency } from "@/lib/format";
import { formatDateLongKo, formatTimeKo } from "@/lib/time";

export const metadata = { title: "예약 완료", robots: { index: false } };

export default async function CompletePage({ params }: { params: Promise<{ slug: string; code: string }> }) {
  const { slug, code } = await params;
  const tenant = await db.tenant.findUnique({ where: { slug } });
  if (!tenant) notFound();

  const booking = await db.booking.findUnique({
    where: { code: code.toUpperCase() },
    include: { customer: true, service: true, staff: true, payment: true },
  });
  if (!booking || booking.tenantId !== tenant.id) notFound();

  const answers = booking.answers ? (JSON.parse(booking.answers) as { question: string; answer: string }[]) : [];

  return (
    <div className="min-h-dvh bg-[var(--bg)]">
      <header className="border-b border-[var(--line)] bg-[var(--surface)]">
        <div className="mx-auto flex h-14 max-w-[720px] items-center gap-2 px-4">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg text-[11px] font-bold text-white" style={{ background: tenant.brandColor }}>
            {tenant.name.slice(0, 1)}
          </span>
          <p className="text-[13px] font-semibold text-[var(--ink)]">{tenant.name}</p>
        </div>
      </header>

      <main className="mx-auto max-w-[560px] px-4 py-8">
        <div className="text-center">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full text-white" style={{ background: "#10B981" }}>
            <Check size={24} strokeWidth={2.6} />
          </span>
          <h1 className="mt-3 text-[22px] font-bold tracking-[-0.03em] text-[var(--ink)]">예약이 확정되었습니다</h1>
          <p className="mt-1 text-[12.5px] text-[var(--muted)]">
            {booking.customer.name} 님, {formatDateLongKo(booking.startAt)} {formatTimeKo(booking.startAt)}에 뵙겠습니다.
          </p>
        </div>

        <div className="mt-6 overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)]">
          <div className="flex items-center justify-between border-b border-dashed border-[var(--line-strong)] px-5 py-3">
            <span className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-[var(--muted)]">
              <Ticket size={13} /> 예약번호
            </span>
            <span className="font-mono text-[14px] font-bold tracking-wide text-[var(--ink)]">{booking.code}</span>
          </div>

          <dl className="space-y-2.5 px-5 py-4 text-[12.5px]">
            <div className="flex justify-between gap-3">
              <dt className="text-[var(--muted)]">서비스</dt>
              <dd className="text-right font-medium text-[var(--ink)]">{booking.service.name}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-[var(--muted)]">일시</dt>
              <dd className="text-right font-medium text-[var(--ink)]">
                {formatDateLongKo(booking.startAt)}
                <br />
                {formatTimeKo(booking.startAt)} – {formatTimeKo(booking.endAt)}
              </dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-[var(--muted)]">담당</dt>
              <dd className="flex items-center gap-1.5 font-medium text-[var(--ink)]">
                <span className="h-2 w-2 rounded-full" style={{ background: booking.staff.color }} />
                {booking.staff.name}
              </dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-[var(--muted)]">금액</dt>
              <dd className="font-semibold text-[var(--ink)]">{formatCurrency(booking.price)}</dd>
            </div>
            {booking.depositAmount > 0 ? (
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">예약금</dt>
                <dd className="font-medium text-emerald-600 dark:text-emerald-400">
                  {formatCurrency(booking.depositAmount)} 결제 완료
                  {booking.payment ? <span className="ml-1 text-[10.5px] font-normal text-[var(--muted)]">· {booking.payment.receiptNo}</span> : null}
                </dd>
              </div>
            ) : null}
            <div className="flex justify-between gap-3 border-t border-[var(--line)] pt-2.5">
              <dt className="text-[var(--muted)]">주소</dt>
              <dd className="text-right text-[var(--ink-soft)]">
                {tenant.address} {tenant.addressDetail ?? ""}
              </dd>
            </div>
            {booking.requestNote ? (
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">요청사항</dt>
                <dd className="max-w-[60%] text-right text-[var(--ink-soft)]">{booking.requestNote}</dd>
              </div>
            ) : null}
            {answers.map((answer) => (
              <div key={answer.question} className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">{answer.question}</dt>
                <dd className="text-right text-[var(--ink-soft)]">{answer.answer}</dd>
              </div>
            ))}
          </dl>

          <div className="border-t border-[var(--line)] bg-[var(--surface-2)] px-5 py-3 text-[11px] leading-relaxed text-[var(--muted)]">
            <p className="flex items-start gap-1.5">
              <Clock size={12} className="mt-0.5 shrink-0" /> 방문 10분 전까지 도착해 주세요. 변경·취소는 방문 24시간 전까지 온라인으로 가능합니다.
            </p>
            <p className="mt-1 flex items-start gap-1.5">
              <Phone size={12} className="mt-0.5 shrink-0" /> 문의 {tenant.phone}
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2">
          <a
            href={`/api/public/ics/${booking.code}`}
            className="inline-flex h-10 items-center justify-center gap-1.5 rounded-xl border border-[var(--line-strong)] bg-[var(--surface)] text-[12.5px] font-semibold text-[var(--ink)]"
          >
            <CalendarPlus size={14} /> 캘린더 추가
          </a>
          <Link
            href={`/book/lookup?tenant=${tenant.slug}&phone=${booking.customer.phone}`}
            className="inline-flex h-10 items-center justify-center gap-1.5 rounded-xl text-[12.5px] font-semibold text-white"
            style={{ background: tenant.brandColor }}
          >
            <CalendarDays size={14} /> 예약 조회 · 변경
          </Link>
        </div>

        {tenant.address ? (
          <a
            href={`https://map.naver.com/p/search/${encodeURIComponent(tenant.address)}`}
            target="_blank"
            rel="noreferrer"
            className="mt-2 flex items-center justify-center gap-1.5 text-[11.5px] text-[var(--muted)] hover:text-[var(--ink)]"
          >
            <MapPin size={11} /> {tenant.address} 지도 보기
          </a>
        ) : null}

        <div className="mt-6 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4 text-center">
          <p className="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--ink-soft)]">
            <Sparkles size={11} /> 궁금한 점이 있으면 AI에게 물어보세요
          </p>
          <p className="mt-1 text-[10.5px] text-[var(--muted)]">주차, 준비사항, 변경 규정까지 24시간 안내합니다.</p>
        </div>

        <p className="mt-6 text-center text-[10.5px] text-[var(--muted)]">
          <Link href={`/book/${tenant.slug}`} className="hover:text-[var(--ink)]">
            새 예약하기
          </Link>
          <span className="mx-2">·</span>
          <Link href="/" className="hover:text-[var(--ink)]">
            ReserveFlow AI
          </Link>
        </p>
      </main>

      <ChatWidget
        tenantSlug={tenant.slug}
        tenantName={tenant.name}
        assistantName={tenant.assistantName}
        brandColor={tenant.brandColor}
        starters={starterSuggestions(tenant.businessType)}
      />
    </div>
  );
}
