"use client";

import { AlertCircle, ArrowLeft, ArrowRight, CalendarDays, Check, ChevronRight, Clock, CreditCard, LoaderCircle, Lock, MapPin, ShieldCheck, Sparkles, User } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { formatCurrency, formatDuration, isValidPhone } from "@/lib/format";
import { addDaysKey, formatDateKo, weekdayKo } from "@/lib/time";

type Service = {
  id: string;
  name: string;
  description: string | null;
  price: number;
  durationMin: number;
  categoryId: string | null;
  categoryName: string;
  depositRequired: boolean;
};

type StaffLite = { id: string; name: string; title: string | null; color: string; serviceIds: string[] };
type Question = { id: string; label: string; type: string; options: string | null; required: boolean };

type DaySlot = { date: string; weekday: number; isClosed: boolean; closedReason?: string; slots: { time: string; staffIds: string[]; capacity: number }[] };

type Props = {
  tenant: {
    slug: string;
    name: string;
    brandColor: string;
    depositEnabled: boolean;
    depositAmount: number;
    cancellationPolicy: string | null;
    phone: string;
  };
  services: Service[];
  categories: { id: string; name: string }[];
  staff: StaffLite[];
  questions: Question[];
  today: string;
  embed?: boolean;
};

const STEPS = ["서비스", "담당자", "날짜 · 시간", "고객 정보", "확인"];

function timeKo(time: string): string {
  const [hour, minute] = time.split(":").map(Number);
  const meridiem = hour < 12 ? "오전" : "오후";
  const h12 = hour % 12 === 0 ? 12 : hour % 12;
  return `${meridiem} ${h12}:${String(minute).padStart(2, "0")}`;
}

export function BookingWizard({ tenant, services, categories, staff, questions, today, embed = false }: Props) {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [categoryId, setCategoryId] = useState(categories[0]?.id ?? "");
  const [serviceId, setServiceId] = useState("");
  const [staffId, setStaffId] = useState("any");
  const [date, setDate] = useState(today);
  const [time, setTime] = useState("");
  const [days, setDays] = useState<DaySlot[]>([]);
  const [loadingDays, setLoadingDays] = useState(false);
  const [customer, setCustomer] = useState({ name: "", phone: "", email: "", note: "" });
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [payment, setPayment] = useState({ method: "CARD", cardNumber: "", expiry: "", cvc: "", holder: "" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const service = services.find((item) => item.id === serviceId) ?? null;
  const filteredStaff = staff.filter((member) => (service ? member.serviceIds.includes(service.id) : true));
  const selectedStaff = staffId === "any" ? null : staff.find((member) => member.id === staffId) ?? null;
  const requiresDeposit = Boolean(service?.depositRequired && tenant.depositEnabled && tenant.depositAmount > 0);
  const depositAmount = requiresDeposit ? tenant.depositAmount : 0;
  const selectedDay = days.find((day) => day.date === date);

  useEffect(() => {
    if (!serviceId) return;
    let cancelled = false;
    setLoadingDays(true);
    const params = new URLSearchParams({ slug: tenant.slug, serviceId, staffId, start: today, days: "21" });
    fetch(`/api/availability?${params.toString()}`)
      .then((response) => response.json())
      .then((data: { days?: DaySlot[] }) => {
        if (cancelled) return;
        const list = data.days ?? [];
        setDays(list);
        const firstOpen = list.find((day) => day.slots.length > 0);
        if (firstOpen && !list.find((day) => day.date === date && day.slots.length > 0)) {
          setDate(firstOpen.date);
          setTime("");
        }
      })
      .catch(() => {
        if (!cancelled) setError("예약 가능한 시간을 불러오지 못했습니다.");
      })
      .finally(() => {
        if (!cancelled) setLoadingDays(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serviceId, staffId, today]);

  const visibleDays = useMemo(() => days.slice(0, 14), [days]);
  const morning = selectedDay?.slots.filter((slot) => Number(slot.time.split(":")[0]) < 12) ?? [];
  const afternoon = selectedDay?.slots.filter((slot) => Number(slot.time.split(":")[0]) >= 12) ?? [];

  function priceLabel(value: number) {
    return value === 0 ? "무료" : formatCurrency(value);
  }

  function next() {
    setError(null);
    if (step === 1 && !serviceId) return setError("서비스를 선택해 주세요.");
    if (step === 3 && !time) return setError("시간을 선택해 주세요.");
    if (step === 4) {
      if (customer.name.trim().length < 2) return setError("이름을 입력해 주세요.");
      if (!isValidPhone(customer.phone)) return setError("연락처를 정확히 입력해 주세요.");
      const missing = questions.find((question) => question.required && !answers[question.id]?.trim());
      if (missing) return setError(`'${missing.label}' 항목을 입력해 주세요.`);
    }
    setStep((current) => Math.min(5, current + 1));
  }

  function back() {
    setError(null);
    setStep((current) => Math.max(1, current - 1));
  }

  async function submit() {
    if (!service) return;
    setError(null);
    setSubmitting(true);
    try {
      const response = await fetch("/api/public/bookings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tenantSlug: tenant.slug,
          serviceId: service.id,
          staffId: staffId === "any" ? null : staffId,
          date,
          time,
          customer: { name: customer.name, phone: customer.phone, email: customer.email },
          requestNote: customer.note,
          answers: Object.entries(answers)
            .filter(([, value]) => value.trim().length > 0)
            .map(([questionId, value]) => ({ question: questions.find((item) => item.id === questionId)?.label ?? questionId, answer: value })),
          payment: requiresDeposit ? { method: payment.method, cardNumber: payment.cardNumber, expiry: payment.expiry, cvc: payment.cvc, holder: payment.holder } : null,
        }),
      });
      const data = (await response.json()) as { ok?: boolean; code?: string; error?: string };
      if (!response.ok || !data.ok || !data.code) {
        setError(data.error ?? "예약을 완료하지 못했습니다.");
        return;
      }
      router.push(`/book/${tenant.slug}/complete/${data.code}`);
    } catch {
      setError("네트워크 오류로 예약을 완료하지 못했습니다. 다시 시도해 주세요.");
    } finally {
      setSubmitting(false);
    }
  }

  const stepTitle = STEPS[step - 1];

  return (
    <div id="booking" className="overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
      <div className="flex items-center gap-1 overflow-x-auto border-b border-[var(--line)] px-3 py-2.5">
        {STEPS.map((label, index) => {
          const number = index + 1;
          const active = step === number;
          const done = step > number;
          return (
            <button
              key={label}
              type="button"
              onClick={() => number < step && setStep(number)}
              className={`flex shrink-0 items-center gap-1.5 rounded-lg px-2 py-1 text-[11px] font-medium transition-colors ${
                active ? "bg-[var(--surface-2)] text-[var(--ink)]" : done ? "text-[var(--ink-soft)]" : "text-[var(--muted)]"
              }`}
            >
              <span
                className={`flex h-4.5 w-4.5 items-center justify-center rounded-full text-[9.5px] font-bold ${
                  done ? "bg-emerald-500 text-white" : active ? "text-white" : "bg-[var(--surface-2)] text-[var(--muted)]"
                }`}
                style={active ? { background: tenant.brandColor } : undefined}
              >
                {done ? <Check size={9} strokeWidth={3} /> : number}
              </span>
              {label}
              {index < STEPS.length - 1 ? <ChevronRight size={11} className="text-[var(--line-strong)]" /> : null}
            </button>
          );
        })}
      </div>

      <div className={embed ? "grid grid-cols-1" : "grid lg:grid-cols-[1fr_290px]"}>
        <div className={`px-4 py-4 sm:px-6 sm:py-5 ${embed ? "min-h-[320px]" : "min-h-[420px]"}`}>
          <div className="mb-4 flex items-baseline justify-between">
            <div>
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">STEP {step} / 5</p>
              <h2 className="mt-0.5 text-[17px] font-bold tracking-[-0.02em] text-[var(--ink)]">{stepTitle}</h2>
            </div>
            {service ? <p className="text-[11.5px] text-[var(--muted)]">{service.name}</p> : null}
          </div>

          {step === 1 ? (
            <div className="space-y-3">
              <div className="flex gap-1.5 overflow-x-auto pb-1">
                {categories.map((category) => (
                  <button
                    key={category.id}
                    type="button"
                    onClick={() => setCategoryId(category.id)}
                    className={`chip h-7 shrink-0 ${categoryImage(categoryId, category.id)}`}
                  >
                    {category.name}
                  </button>
                ))}
              </div>
              <div className={embed ? "grid gap-2" : "grid gap-2 sm:grid-cols-2"}>
                {services
                  .filter((item) => item.categoryId === categoryId || (!item.categoryId && categoryId === ""))
                  .map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setServiceId(item.id);
                        setStaffId("any");
                        setTime("");
                      }}
                      className={`rounded-xl border p-3 text-left transition-all ${
                        serviceId === item.id ? "border-[var(--brand)] bg-[var(--brand-soft)]/50 ring-1 ring-[var(--brand)]/30" : "border-[var(--line)] bg-[var(--surface)] hover:border-[var(--line-strong)]"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-[13px] font-semibold text-[var(--ink)]">{item.name}</p>
                        <p className="shrink-0 text-[12.5px] font-semibold tabular-nums" style={{ color: tenant.brandColor }}>
                          {priceLabel(item.price)}
                        </p>
                      </div>
                      {item.description ? <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-[var(--muted)]">{item.description}</p> : null}
                      <p className="mt-1.5 flex items-center gap-1 text-[10.5px] text-[var(--muted)]">
                        <Clock size={10} /> {formatDuration(item.durationMin)}
                        {item.depositRequired && tenant.depositEnabled ? <span className="ml-1 rounded bg-[var(--surface-2)] px-1 py-0.5 text-[9px]">예약금 {formatCurrency(tenant.depositAmount)}</span> : null}
                      </p>
                    </button>
                  ))}
              </div>
              {services.filter((item) => item.categoryId === categoryId || (!item.categoryId && categoryId === "")).length === 0 ? (
                <p className="rounded-lg border border-dashed border-[var(--line-strong)] px-3 py-6 text-center text-[12px] text-[var(--muted)]">이 카테고리에 등록된 서비스가 없습니다.</p>
              ) : null}
            </div>
          ) : null}

          {step === 2 ? (
            <div className={embed ? "grid gap-2" : "grid gap-2 sm:grid-cols-2"}>
              <button
                type="button"
                onClick={() => {
                  setStaffId("any");
                  setTime("");
                }}
                className={`rounded-xl border p-3 text-left transition-all ${
                  staffId === "any" ? "border-[var(--brand)] bg-[var(--brand-soft)]/50 ring-1 ring-[var(--brand)]/30" : "border-[var(--line)] hover:border-[var(--line-strong)]"
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[var(--surface-2)] text-[var(--ink-soft)]">
                    <Sparkles size={14} />
                  </span>
                  <div>
                    <p className="text-[13px] font-semibold text-[var(--ink)]">빠른 예약</p>
                    <p className="text-[10.5px] text-[var(--muted)]">가장 빠른 담당자로 배정</p>
                  </div>
                </div>
              </button>
              {filteredStaff.map((member) => (
                <button
                  key={member.id}
                  type="button"
                  onClick={() => {
                    setStaffId(member.id);
                    setTime("");
                  }}
                  className={`rounded-xl border p-3 text-left transition-all ${
                    staffId === member.id ? "border-[var(--brand)] bg-[var(--brand-soft)]/50 ring-1 ring-[var(--brand)]/30" : "border-[var(--line)] hover:border-[var(--line-strong)]"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className="flex h-8 w-8 items-center justify-center rounded-full text-[11px] font-bold text-white" style={{ background: member.color }}>
                      {member.name.slice(-2)}
                    </span>
                    <div>
                      <p className="text-[13px] font-semibold text-[var(--ink)]">{member.name}</p>
                      <p className="text-[10.5px] text-[var(--muted)]">{member.title ?? "담당"}</p>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          ) : null}

          {step === 3 ? (
            <div className="space-y-4">
              <div className="flex gap-1.5 overflow-x-auto pb-1">
                {(loadingDays ? Array.from({ length: 10 }, (_, index) => ({ date: addDaysKey(today, index), weekday: 0, isClosed: false, slots: [], skeleton: true })) : visibleDays).map((day, index) => {
                  const isSkeleton = "skeleton" in day;
                  const disabled = isSkeleton || day.isClosed || day.slots.length === 0;
                  return (
                    <button
                      key={day.date}
                      type="button"
                      data-day={day.date}
                      disabled={disabled}
                      onClick={() => {
                        setDate(day.date);
                        setTime("");
                      }}
                      className={`flex w-13 shrink-0 flex-col items-center gap-0.5 rounded-xl border px-1 py-2 transition-all ${
                        date === day.date
                          ? "border-transparent text-white"
                          : disabled
                            ? "border-[var(--line)] bg-[var(--surface-2)] text-[var(--muted)] opacity-60"
                            : "border-[var(--line)] text-[var(--ink-soft)] hover:border-[var(--line-strong)]"
                      }`}
                      style={date === day.date ? { background: tenant.brandColor } : undefined}
                    >
                      <span className="text-[9.5px] font-medium">{weekdayKo(day.weekday)}</span>
                      <span className="text-[15px] font-bold tabular-nums">{Number(day.date.slice(8))}</span>
                      <span className="text-[8.5px]">{isSkeleton ? "…" : day.isClosed ? "휴무" : day.slots.length === 0 ? "마감" : `${day.slots.length}자리`}</span>
                    </button>
                  );
                })}
              </div>

              {loadingDays ? (
                <div className="flex items-center gap-2 py-8 text-[12px] text-[var(--muted)]">
                  <LoaderCircle size={14} className="animate-spin" /> 실시간 잔여 시간을 확인하고 있어요
                </div>
              ) : selectedDay && selectedDay.slots.length > 0 ? (
                <div className="space-y-3">
                  {[
                    { label: "오전", slots: morning },
                    { label: "오후", slots: afternoon },
                  ].map((group) =>
                    group.slots.length > 0 ? (
                      <div key={group.label}>
                        <p className="mb-1.5 text-[11px] font-semibold text-[var(--muted)]">{group.label}</p>
                        <div className="grid grid-cols-3 gap-1.5 sm:grid-cols-4">
                          {group.slots.map((slot) => (
                            <button
                              key={slot.time}
                              type="button"
                              data-slot={slot.time}
                              onClick={() => setTime(slot.time)}
                              className={`h-9 rounded-lg border text-[12px] font-medium tabular-nums transition-all ${
                                time === slot.time ? "border-transparent text-white" : "border-[var(--line-strong)] text-[var(--ink)] hover:border-[var(--ink-soft)]"
                              }`}
                              style={time === slot.time ? { background: tenant.brandColor } : undefined}
                            >
                              {timeKo(slot.time)}
                            </button>
                          ))}
                        </div>
                      </div>
                    ) : null,
                  )}
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-[var(--line-strong)] px-4 py-8 text-center">
                  <p className="text-[13px] font-semibold text-[var(--ink)]">{formatDateKo(date)}는 예약이 어렵습니다</p>
                  <p className="mt-1 text-[11.5px] text-[var(--muted)]">{selectedDay?.closedReason ?? "다른 날짜를 선택해 주세요."}</p>
                </div>
              )}
            </div>
          ) : null}

          {step === 4 ? (
            <div className="space-y-3">
              <div className="grid gap-2 sm:grid-cols-2">
                <div>
                  <label className="label" htmlFor="book-name">
                    이름 <span className="text-rose-500">*</span>
                  </label>
                  <input id="book-name" className="field" value={customer.name} onChange={(event) => setCustomer({ ...customer, name: event.target.value })} placeholder="홍길동" autoComplete="name" />
                </div>
                <div>
                  <label className="label" htmlFor="book-phone">
                    연락처 <span className="text-rose-500">*</span>
                  </label>
                  <input
                    id="book-phone"
                    className="field"
                    inputMode="tel"
                    value={customer.phone}
                    onChange={(event) => setCustomer({ ...customer, phone: event.target.value.replace(/[^\d-]/g, "") })}
                    placeholder="010-1234-5678"
                    autoComplete="tel"
                  />
                </div>
              </div>
              <div>
                <label className="label" htmlFor="book-email" >
                  이메일 <span className="font-normal text-[var(--muted)]">(선택)</span>
                </label>
                <input id="book-email" className="field" type="email" value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} placeholder="you@example.com" autoComplete="email" />
              </div>
              <div>
                <label className="label" htmlFor="book-note">
                  요청사항 <span className="font-normal text-[var(--muted)]">(선택)</span>
                </label>
                <textarea
                  id="book-note"
                  className="field min-h-[70px]"
                  value={customer.note}
                  onChange={(event) => setCustomer({ ...customer, note: event.target.value })}
                  placeholder="예: 조용한 자리로 부탁드려요, 주차 등록 필요"
                />
              </div>

              {questions.length > 0 ? (
                <div className="space-y-2 rounded-xl border border-[var(--line)] bg-[var(--surface-2)] p-3">
                  <p className="text-[11px] font-semibold text-[var(--ink-soft)]">매장 추가 확인</p>
                  {questions.map((question) => (
                    <div key={question.id}>
                      <label className="label" htmlFor={`q-${question.id}`}>
                        {question.label} {question.required ? <span className="text-rose-500">*</span> : null}
                      </label>
                      {question.type === "SELECT" ? (
                        <select id={`q-${question.id}`} className="field" value={answers[question.id] ?? ""} onChange={(event) => setAnswers({ ...answers, [question.id]: event.target.value })}>
                          <option value="">선택해 주세요</option>
                          {(question.options ? (JSON.parse(question.options) as string[]) : []).map((option) => (
                            <option key={option} value={option}>
                              {option}
                            </option>
                          ))}
                        </select>
                      ) : question.type === "CHECKBOX" ? (
                        <label className="flex items-center gap-2 text-[12px] text-[var(--ink-soft)]">
                          <input
                            id={`q-${question.id}`}
                            type="checkbox"
                            checked={answers[question.id] === "동의"}
                            onChange={(event) => setAnswers({ ...answers, [question.id]: event.target.checked ? "동의" : "" })}
                            className="h-4 w-4 rounded"
                          />
                          예
                        </label>
                      ) : (
                        <input id={`q-${question.id}`} className="field" value={answers[question.id] ?? ""} onChange={(event) => setAnswers({ ...answers, [question.id]: event.target.value })} />
                      )}
                    </div>
                  ))}
                </div>
              ) : null}

              <p className="flex items-start gap-1.5 text-[10.5px] leading-relaxed text-[var(--muted)]">
                <ShieldCheck size={12} className="mt-0.5 shrink-0" /> 입력하신 정보는 예약 안내 목적으로만 사용되며, 예약 확정 시 알림톡이 발송됩니다.
              </p>
            </div>
          ) : null}

          {step === 5 ? (
            <div className="space-y-3">
              <div className="rounded-xl border border-[var(--line)] bg-[var(--surface-2)] p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">예약 내용</p>
                <dl className="mt-2 space-y-1.5 text-[12.5px]">
                  <div className="flex justify-between gap-3">
                    <dt className="text-[var(--muted)]">서비스</dt>
                    <dd className="font-medium text-[var(--ink)]">{service?.name}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[var(--muted)]">일시</dt>
                    <dd className="font-medium text-[var(--ink)]">
                      {formatDateKo(date)} {timeKo(time)}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[var(--muted)]">담당</dt>
                    <dd className="font-medium text-[var(--ink)]">{selectedStaff?.name ?? "빠른 배정"}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[var(--muted)]">고객</dt>
                    <dd className="font-medium text-[var(--ink)]">
                      {customer.name} · {customer.phone}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3 border-t border-[var(--line)] pt-1.5">
                    <dt className="text-[var(--muted)]">결제 금액</dt>
                    <dd className="text-[14px] font-bold text-[var(--ink)]">{depositAmount > 0 ? `${formatCurrency(depositAmount)} (예약금)` : formatCurrency(service?.price ?? 0)}</dd>
                  </div>
                </dl>
              </div>

              {depositAmount > 0 ? (
                <div className="space-y-2">
                  <div className="flex gap-1.5">
                    {[
                      { value: "CARD", label: "카드" },
                      { value: "KAKAO_PAY", label: "카카오페이" },
                      { value: "NAVER_PAY", label: "네이버페이" },
                    ].map((method) => (
                      <button
                        key={method.value}
                        type="button"
                        onClick={() => setPayment({ ...payment, method: method.value })}
                        className={`chip h-7 flex-1 justify-center ${payment.method === method.value ? "chip-active" : ""}`}
                      >
                        {method.label}
                      </button>
                    ))}
                  </div>

                  {payment.method === "CARD" ? (
                    <div className="space-y-2 rounded-xl border border-[var(--line)] p-3">
                      <div>
                        <label className="label" htmlFor="card-number">
                          카드 번호
                        </label>
                        <div className="relative">
                          <CreditCard size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
                          <input
                            id="card-number"
                            className="field pl-9 tabular-nums"
                            inputMode="numeric"
                            value={payment.cardNumber}
                            onChange={(event) => {
                              const digits = event.target.value.replace(/\D/g, "").slice(0, 16);
                              setPayment({ ...payment, cardNumber: digits.replace(/(\d{4})(?=\d)/g, "$1 ") });
                            }}
                            placeholder="4242 4242 4242 4242"
                          />
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="label" htmlFor="card-expiry">
                            유효기간
                          </label>
                          <input
                            id="card-expiry"
                            className="field tabular-nums"
                            placeholder="MM/YY"
                            value={payment.expiry}
                            onChange={(event) => {
                              let value = event.target.value.replace(/\D/g, "").slice(0, 4);
                              if (value.length > 2) value = `${value.slice(0, 2)}/${value.slice(2)}`;
                              setPayment({ ...payment, expiry: value });
                            }}
                          />
                        </div>
                        <div>
                          <label className="label" htmlFor="card-cvc">
                            CVC
                          </label>
                          <input
                            id="card-cvc"
                            className="field tabular-nums"
                            placeholder="123"
                            inputMode="numeric"
                            value={payment.cvc}
                            onChange={(event) => setPayment({ ...payment, cvc: event.target.value.replace(/\D/g, "").slice(0, 4) })}
                          />
                        </div>
                      </div>
                      <div>
                        <label className="label" htmlFor="card-holder">
                          소유자 이름
                        </label>
                        <input id="card-holder" className="field" value={payment.holder} onChange={(event) => setPayment({ ...payment, holder: event.target.value })} placeholder="HONGGILDONG" />
                      </div>
                      <p className="text-[10px] leading-relaxed text-[var(--muted)]">
                        <Lock size={9} className="mr-1 inline" /> 데모 결제입니다. 실제 카드 정보를 입력하지 마세요. (테스트 카드 4242 4242 4242 4242 / 12/29 / 123)
                      </p>
                    </div>
                  ) : (
                    <div className="rounded-xl border border-[var(--line)] p-4 text-center">
                      <p className="text-[12.5px] font-semibold text-[var(--ink)]">{payment.method === "KAKAO_PAY" ? "카카오페이" : "네이버페이"}로 결제</p>
                      <p className="mt-1 text-[11px] text-[var(--muted)]">확인 버튼을 누르면 간편결제 창이 열린 것으로 처리됩니다.</p>
                    </div>
                  )}
                </div>
              ) : null}

              <p className="text-[10.5px] leading-relaxed text-[var(--muted)]">{tenant.cancellationPolicy}</p>
            </div>
          ) : null}

          {error ? (
            <p className="mt-3 flex items-start gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-[11.5px] text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
              <AlertCircle size={13} className="mt-0.5 shrink-0" /> {error}
            </p>
          ) : null}

          {embed && service ? (
            <p className="mt-4 rounded-lg bg-[var(--surface-2)] px-3 py-2 text-[11px] text-[var(--muted)]">
              {service.name} · {depositAmount > 0 ? `예약금 ${formatCurrency(depositAmount)}` : formatCurrency(service.price)} · {formatDuration(service.durationMin)}
              {time ? ` · ${formatDateKo(date)} ${timeKo(time)}` : ""}
            </p>
          ) : null}

          <div className="mt-5 flex items-center justify-between gap-2">
            <button type="button" onClick={back} disabled={step === 1} className={`inline-flex h-9 items-center gap-1 rounded-lg px-3 text-[12.5px] font-semibold text-[var(--ink-soft)] hover:bg-[var(--surface-2)] disabled:opacity-0`}>
              <ArrowLeft size={13} /> 이전
            </button>
            {step < 5 ? (
              <button
                type="button"
                onClick={next}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg px-4 text-[12.5px] font-semibold text-white transition-opacity hover:opacity-90"
                style={{ background: tenant.brandColor }}
              >
                다음 <ArrowRight size={13} />
              </button>
            ) : (
              <button
                type="button"
                onClick={submit}
                disabled={submitting}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg px-4 text-[12.5px] font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60"
                style={{ background: tenant.brandColor }}
              >
                {submitting ? <LoaderCircle size={13} className="animate-spin" /> : <Check size={13} />}
                {submitting ? "예약 확정 중…" : depositAmount > 0 ? `${formatCurrency(depositAmount)} 결제하고 예약` : "예약 확정"}
              </button>
            )}
          </div>
        </div>

        {/* Summary column */}
        <aside className={`border-t border-[var(--line)] bg-[var(--surface-2)] px-4 py-4 lg:border-l lg:border-t-0 ${embed ? "hidden" : ""}`}>
          <p className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">예약 요약</p>
          <div className="mt-2.5 space-y-2.5 text-[12px]">
            <div className="flex items-start gap-2">
              <CalendarDays size={13} className="mt-0.5 text-[var(--muted)]" />
              <div>
                <p className="font-medium text-[var(--ink)]">{service ? service.name : "서비스를 선택하세요"}</p>
                <p className="text-[10.5px] text-[var(--muted)]">{service ? formatDuration(service.durationMin) : "—"}</p>
              </div>
            </div>
            <div className="flex items-start gap-2">
              <User size={13} className="mt-0.5 text-[var(--muted)]" />
              <p className="text-[var(--ink-soft)]">{selectedStaff?.name ?? (staffId === "any" ? "빠른 배정" : "담당자를 선택하세요")}</p>
            </div>
            <div className="flex items-start gap-2">
              <Clock size={13} className="mt-0.5 text-[var(--muted)]" />
              <p className="text-[var(--ink-soft)]">{time ? `${formatDateKo(date)} ${timeKo(time)}` : "날짜와 시간을 선택하세요"}</p>
            </div>
            <div className="flex items-start gap-2">
              <MapPin size={13} className="mt-0.5 text-[var(--muted)]" />
              <p className="text-[var(--ink-soft)]">{tenant.name}</p>
            </div>
          </div>

          <div className="mt-3 border-t border-[var(--line)] pt-3">
            <div className="flex items-center justify-between text-[12px]">
              <span className="text-[var(--muted)]">시술 금액</span>
              <span className="font-medium text-[var(--ink)]">{formatCurrency(service?.price ?? 0)}</span>
            </div>
            {depositAmount > 0 ? (
              <div className="mt-1 flex items-center justify-between text-[12px]">
                <span className="text-[var(--muted)]">예약금 (지금 결제)</span>
                <span className="font-semibold" style={{ color: tenant.brandColor }}>
                  {formatCurrency(depositAmount)}
                </span>
              </div>
            ) : null}
            <p className="mt-2 text-[10px] leading-relaxed text-[var(--muted)]">
              {depositAmount > 0 ? "예약금은 방문 시 결제 금액에서 차감됩니다." : "결제 없이 예약이 확정됩니다."}
            </p>
          </div>

          <div className="mt-3 rounded-lg border border-[var(--line)] bg-[var(--surface)] p-2.5">
            <p className="flex items-center gap-1 text-[10.5px] font-semibold text-[var(--ink-soft)]">
              <ShieldCheck size={11} /> 안심 예약
            </p>
            <p className="mt-1 text-[10px] leading-relaxed text-[var(--muted)]">방문 24시간 전까지 무료 변경·취소 · 예약 확정 알림톡 발송</p>
          </div>

          {!embed ? <p className="mt-3 text-[10px] text-[var(--muted)]">문의 {tenant.phone}</p> : null}
        </aside>
      </div>
    </div>
  );
}

function categoryImage(activeId: string, id: string): string {
  return activeId === id ? "chip-active" : "";
}
