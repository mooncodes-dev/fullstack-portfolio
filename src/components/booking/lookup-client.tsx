"use client";

import { AlertCircle, CalendarClock, Check, LoaderCircle, Phone, Search, Ticket, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { formatCurrency } from "@/lib/format";
import { formatDateLongKo, formatTimeKo, todayKey, weekdayKo, addDaysKey } from "@/lib/time";

type Booking = {
  id: string;
  code: string;
  tenantSlug: string;
  tenantName: string;
  serviceId: string;
  serviceName: string;
  durationMin: number;
  staffId: string;
  staffName: string;
  startAt: string;
  endAt: string;
  status: string;
  price: number;
  depositAmount: number;
  paymentStatus: string;
  receiptNo: string | null;
  requestNote: string | null;
  canCancel: boolean;
  canReschedule: boolean;
  hoursUntil: number;
};

type DaySlot = { date: string; weekday: number; isClosed: boolean; closedReason?: string; slots: { time: string; staffIds: string[] }[] };

const STATUS_LABEL: Record<string, string> = {
  PENDING: "확정 대기",
  CONFIRMED: "예약 확정",
  COMPLETED: "방문 완료",
  CANCELLED: "취소",
  NO_SHOW: "노쇼",
};

export function LookupClient({
  tenants,
  defaultTenant,
  defaultPhone,
}: {
  tenants: { slug: string; name: string }[];
  defaultTenant: string | null;
  defaultPhone: string;
}) {
  const [tenantSlug, setTenantSlug] = useState(defaultTenant ?? tenants[0]?.slug ?? "");
  const [phone, setPhone] = useState(defaultPhone);
  const [code, setCode] = useState("");
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [customerName, setCustomerName] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [manageFor, setManageFor] = useState<string | null>(null);
  const [manageMode, setManageMode] = useState<"cancel" | "reschedule" | null>(null);

  async function search() {
    setLoading(true);
    setMessage(null);
    try {
      const response = await fetch("/api/public/lookup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenantSlug, phone, code: code.trim() || undefined }),
      });
      const data = (await response.json()) as { ok?: boolean; bookings?: Booking[]; customerName?: string; error?: string; message?: string };
      if (!response.ok || !data.ok) {
        setMessage({ tone: "error", text: data.error ?? "조회하지 못했습니다." });
        setBookings([]);
        return;
      }
      setBookings(data.bookings ?? []);
      setCustomerName(data.customerName ?? null);
      if ((data.bookings ?? []).length === 0) setMessage({ tone: "error", text: data.message ?? "예약 내역이 없습니다." });
    } catch {
      setMessage({ tone: "error", text: "네트워크 오류가 발생했습니다." });
    } finally {
      setLoading(false);
    }
  }

  async function manage(action: "cancel" | "reschedule", booking: Booking, payload?: { date: string; time: string }) {
    setLoading(true);
    setMessage(null);
    try {
      const response = await fetch("/api/public/manage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, tenantSlug: booking.tenantSlug, code: booking.code, phone, ...payload }),
      });
      const data = (await response.json()) as { ok?: boolean; message?: string; error?: string };
      if (!response.ok || !data.ok) {
        setMessage({ tone: "error", text: data.error ?? "처리하지 못했습니다." });
        return;
      }
      const okMessage = data.message ?? "처리했습니다.";
      setManageFor(null);
      setManageMode(null);
      await search();
      setMessage({ tone: "ok", text: okMessage });
    } catch {
      setMessage({ tone: "error", text: "네트워크 오류가 발생했습니다." });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4 sm:p-5">
        <p className="flex items-center gap-1.5 text-[13px] font-semibold text-[var(--ink)]">
          <Search size={14} /> 예약 조회
        </p>
        <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">예약 시 입력한 연락처로 조회합니다. 예약번호를 함께 입력하면 더 정확합니다.</p>

        <div className="mt-3 space-y-2">
          <div>
            <label className="label" htmlFor="lookup-tenant">
              매장
            </label>
            <select id="lookup-tenant" className="field" value={tenantSlug} onChange={(event) => setTenantSlug(event.target.value)}>
              {tenants.map((tenant) => (
                <option key={tenant.slug} value={tenant.slug}>
                  {tenant.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="lookup-phone">
                연락처
              </label>
              <input
                id="lookup-phone"
                className="field tabular-nums"
                inputMode="tel"
                value={phone}
                onChange={(event) => setPhone(event.target.value.replace(/[^\d-]/g, ""))}
                placeholder="010-1234-5678"
              />
            </div>
            <div>
              <label className="label" htmlFor="lookup-code">
                예약번호 <span className="font-normal text-[var(--muted)]">(선택)</span>
              </label>
              <input id="lookup-code" className="field font-mono uppercase" value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder="RF-XXXXXX" />
            </div>
          </div>
          <button
            type="button"
            onClick={search}
            disabled={loading || phone.replace(/\D/g, "").length < 9}
            className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-lg bg-[var(--ink)] text-[12.5px] font-semibold text-[var(--surface)] disabled:opacity-50"
          >
            {loading ? <LoaderCircle size={13} className="animate-spin" /> : <Search size={13} />} 예약 찾기
          </button>
        </div>
      </div>

      {message ? (
        <div
          className={`flex items-start gap-1.5 rounded-lg border px-3 py-2 text-[11.5px] ${
            message.tone === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300"
              : "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-300"
          }`}
        >
          <AlertCircle size={13} className="mt-0.5 shrink-0" />
          {message.text}
        </div>
      ) : null}

      {bookings && bookings.length > 0 ? (
        <div className="space-y-2.5">
          <p className="text-[11.5px] text-[var(--muted)]">
            {customerName} 님의 예약 {bookings.length}건
          </p>
          {bookings.map((booking) => {
            const start = new Date(booking.startAt);
            const isOpen = manageFor === booking.id;
            return (
              <div key={booking.id} className="overflow-hidden rounded-xl border border-[var(--line)] bg-[var(--surface)]">
                <div className="flex items-start justify-between gap-2 px-4 py-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${booking.status === "CONFIRMED" ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300" : booking.status === "CANCELLED" || booking.status === "NO_SHOW" ? "bg-[var(--surface-2)] text-[var(--muted)]" : "bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300"}`}>
                        {STATUS_LABEL[booking.status] ?? booking.status}
                      </span>
                      <span className="font-mono text-[10.5px] text-[var(--muted)]">{booking.code}</span>
                    </div>
                    <p className="mt-1 text-[13px] font-semibold text-[var(--ink)]">{booking.serviceName}</p>
                    <p className="text-[11.5px] text-[var(--muted)]">
                      {formatDateLongKo(start)} {formatTimeKo(start)} · {booking.staffName}
                    </p>
                    <p className="mt-0.5 text-[10.5px] text-[var(--muted)]">
                      {formatCurrency(booking.price)}
                      {booking.depositAmount > 0 ? ` · 예약금 ${formatCurrency(booking.depositAmount)} ${booking.paymentStatus === "PAID" ? "결제" : booking.paymentStatus === "REFUNDED" ? "환불" : ""}` : ""}
                    </p>
                  </div>
                  {booking.canCancel || booking.canReschedule ? (
                    <div className="flex shrink-0 flex-col gap-1">
                      {booking.canReschedule ? (
                        <button
                          type="button"
                          onClick={() => {
                            setManageFor(isOpen && manageMode === "reschedule" ? null : booking.id);
                            setManageMode(isOpen && manageMode === "reschedule" ? null : "reschedule");
                          }}
                          className="inline-flex h-7 items-center gap-1 rounded-md border border-[var(--line-strong)] px-2 text-[10.5px] font-medium text-[var(--ink-soft)]"
                        >
                          <CalendarClock size={11} /> 변경
                        </button>
                      ) : null}
                      {booking.canCancel ? (
                        <button
                          type="button"
                          onClick={() => {
                            if (window.confirm("예약을 취소하시겠어요? 예약금은 3~5영업일 내 환불됩니다.")) {
                              void manage("cancel", booking);
                            }
                          }}
                          className="inline-flex h-7 items-center gap-1 rounded-md border border-rose-200 px-2 text-[10.5px] font-medium text-rose-600 dark:border-rose-500/30 dark:text-rose-400"
                        >
                          <X size={11} /> 취소
                        </button>
                      ) : null}
                    </div>
                  ) : null}
                </div>

                {isOpen && manageMode === "reschedule" ? (
                  <ReschedulePanel booking={booking} onCancel={() => { setManageFor(null); setManageMode(null); }} onSubmit={(date, time) => manage("reschedule", booking, { date, time })} submitting={loading} />
                ) : null}

                {booking.status === "CONFIRMED" && !booking.canCancel ? (
                  <p className="border-t border-[var(--line)] bg-[var(--surface-2)] px-4 py-2 text-[10.5px] text-[var(--muted)]">
                    방문 24시간 이내에는 온라인 변경이 어렵습니다. 매장으로 연락해 주세요.
                  </p>
                ) : null}
              </div>
            );
          })}
        </div>
      ) : null}

      {bookings && bookings.length === 0 ? (
        <div className="rounded-xl border border-dashed border-[var(--line-strong)] px-4 py-8 text-center">
          <Ticket size={18} className="mx-auto text-[var(--muted)]" />
          <p className="mt-2 text-[12.5px] font-medium text-[var(--ink)]">조회된 예약이 없습니다</p>
          <p className="mt-0.5 text-[11px] text-[var(--muted)]">연락처를 다시 확인하거나 매장으로 문의해 주세요.</p>
        </div>
      ) : null}

      <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
        <p className="text-[11.5px] font-semibold text-[var(--ink)]">변경 · 취소 규정</p>
        <p className="mt-1 text-[11px] leading-relaxed text-[var(--muted)]">
          방문 24시간 전까지 온라인으로 무료 변경·취소가 가능합니다. 이후에는 매장으로 연락해 주세요. 예약금 환불은 카드사 기준 3~5영업일이 소요됩니다.
        </p>
        <div className="mt-2 flex flex-wrap gap-3 text-[11px]">
          {tenants.slice(0, 3).map((tenant) => (
            <Link key={tenant.slug} href={`/book/${tenant.slug}`} className="text-[var(--brand)] hover:underline">
              {tenant.name} 예약하기
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}

function ReschedulePanel({
  booking,
  onCancel,
  onSubmit,
  submitting,
}: {
  booking: Booking;
  onCancel: () => void;
  onSubmit: (date: string, time: string) => void;
  submitting: boolean;
}) {
  const [days, setDays] = useState<DaySlot[]>([]);
  const [date, setDate] = useState(todayKey());
  const [time, setTime] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetch(`/api/availability?slug=${booking.tenantSlug}&serviceId=${booking.serviceId}&staffId=${booking.staffId}&start=${todayKey()}&days=14`)
      .then((response) => response.json())
      .then((data: { days?: DaySlot[] }) => {
        if (cancelled) return;
        const list = data.days ?? [];
        setDays(list);
        const first = list.find((day) => day.slots.length > 0);
        if (first) setDate(first.date);
      })
      .catch(() => {
        if (!cancelled) setDays([]);
      });
    return () => {
      cancelled = true;
    };
  }, [booking.tenantSlug, booking.serviceId, booking.staffId]);

  const selected = days.find((day) => day.date === date);

  return (
    <div className="border-t border-[var(--line)] bg-[var(--surface-2)] px-4 py-3">
      <p className="text-[11px] font-semibold text-[var(--ink)]">변경할 시간 선택</p>
      <div className="mt-2 flex gap-1.5 overflow-x-auto pb-1">
        {days.slice(0, 10).map((day) => (
          <button
            key={day.date}
            type="button"
            disabled={day.isClosed || day.slots.length === 0}
            onClick={() => {
              setDate(day.date);
              setTime("");
            }}
            className={`flex w-11 shrink-0 flex-col items-center rounded-lg border py-1.5 text-[10px] ${
              date === day.date ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : day.slots.length === 0 ? "border-[var(--line)] text-[var(--muted)] opacity-50" : "border-[var(--line-strong)] text-[var(--ink-soft)]"
            }`}
          >
            <span>{weekdayKo(day.weekday)}</span>
            <span className="text-[12px] font-bold tabular-nums">{Number(day.date.slice(8))}</span>
          </button>
        ))}
        {days.length === 0 ? <span className="py-2 text-[10.5px] text-[var(--muted)]">가능한 날짜를 불러오는 중…</span> : null}
      </div>

      {selected ? (
        <div className="mt-2 grid grid-cols-4 gap-1.5">
          {selected.slots.slice(0, 16).map((slot) => (
            <button
              key={slot.time}
              type="button"
              onClick={() => setTime(slot.time)}
              className={`h-8 rounded-md border text-[11px] tabular-nums ${time === slot.time ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-[var(--line-strong)] text-[var(--ink-soft)]"}`}
            >
              {slot.time}
            </button>
          ))}
          {selected.slots.length === 0 ? <p className="col-span-4 py-2 text-[10.5px] text-[var(--muted)]">{selected.closedReason ?? "이 날은 예약이 어렵습니다."}</p> : null}
        </div>
      ) : null}

      <div className="mt-2 flex gap-2">
        <button
          type="button"
          disabled={!time || submitting}
          onClick={() => onSubmit(date, time)}
          className="inline-flex h-8 items-center gap-1 rounded-md bg-[var(--ink)] px-3 text-[11px] font-semibold text-[var(--surface)] disabled:opacity-50"
        >
          {submitting ? <LoaderCircle size={11} className="animate-spin" /> : <Check size={11} />} 변경 확정
        </button>
        <button type="button" onClick={onCancel} className="inline-flex h-8 items-center rounded-md px-2 text-[11px] text-[var(--muted)]">
          닫기
        </button>
      </div>
    </div>
  );
}
