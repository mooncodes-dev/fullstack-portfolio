"use client";

import {
  AlertCircle,
  BellRing,
  CalendarPlus,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  GripVertical,
  LoaderCircle,
  MapPin,
  Phone,
  User,
  X,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, useTransition } from "react";

import {
  createBookingAction,
  moveBookingAction,
  rescheduleBookingAction,
  sendBookingMessageAction,
  setBookingStatusAction,
  updateBookingMemoAction,
} from "@/app/actions/booking";
import { Modal, Drawer } from "@/components/ui/modal";
import { Avatar, Badge, Button, EmptyState, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { BOOKING_STATUS_META, CHANNEL_LABELS } from "@/lib/constants";
import { formatCurrency, formatDuration } from "@/lib/format";
import {
  addDaysKey,
  addMonths,
  formatDateKo,
  formatDateLongKo,
  formatMonthKo,
  formatTime,
  kstParts,
  parseDateKey,
  todayKey,
  weekdayKo,
} from "@/lib/time";

export type CalendarBooking = {
  id: string;
  code: string;
  startAt: string;
  endAt: string;
  status: string;
  price: number;
  channel: string;
  customerId: string;
  customerName: string;
  customerPhone: string;
  customerTags: string;
  serviceId: string;
  serviceName: string;
  durationMin: number;
  staffId: string;
  staffName: string;
  staffColor: string;
  requestNote: string | null;
  depositAmount: number;
  paymentStatus: string;
};

export type CalendarStaff = { id: string; name: string; color: string; title: string | null };
export type CalendarService = { id: string; name: string; price: number; durationMin: number; category: string };

type Props = {
  view: "day" | "week" | "month";
  date: string;
  days: string[];
  bookings: CalendarBooking[];
  staff: CalendarStaff[];
  services: CalendarService[];
  hours: { weekday: number; openTime: string; closeTime: string; isClosed: boolean }[];
  holidays: { date: string; reason: string }[];
  customers: { id: string; name: string; phone: string }[];
  staffFilter: string;
  autoOpenNew: boolean;
  tenantSlug: string;
};

const HOUR_PX = 58;

function minutesOf(iso: string): number {
  const parts = kstParts(new Date(iso));
  return parts.hour * 60 + parts.minute;
}

function timeLabel(iso: string): string {
  return formatTime(new Date(iso));
}

/** Store-local (KST) date key for an ISO instant — never rely on UTC slicing. */
function localDate(iso: string): string {
  const parts = kstParts(new Date(iso));
  return `${parts.year}-${String(parts.month).padStart(2, "0")}-${String(parts.day).padStart(2, "0")}`;
}

function isoFor(date: string, minutes: number): string {
  const { year, month, day } = parseDateKey(date);
  const utc = Date.UTC(year, month - 1, day, Math.floor(minutes / 60), minutes % 60) - 9 * 3600_000;
  return new Date(utc).toISOString();
}

export function CalendarBoard(props: Props) {
  const { view, date, days, bookings, staff, services, hours, holidays, customers, tenantSlug } = props;
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [staffFilter, setStaffFilter] = useState(props.staffFilter);
  const [selected, setSelected] = useState<CalendarBooking | null>(null);
  const [createState, setCreateState] = useState<{ date: string; time: string; staffId: string } | null>(
    props.autoOpenNew ? { date, time: "10:00", staffId: "" } : null,
  );
  const [toast, setToast] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [dragId, setDragId] = useState<string | null>(null);
  const [dropHint, setDropHint] = useState<string | null>(null);

  const visibleStaff = staffFilter === "all" ? staff : staff.filter((member) => member.id === staffFilter);

  const gridStart = useMemo(() => {
    const opens = hours.filter((row) => !row.isClosed).map((row) => Number(row.openTime.split(":")[0]));
    const closes = hours.filter((row) => !row.isClosed).map((row) => Number(row.closeTime.split(":")[0]) + (Number(row.closeTime.split(":")[1]) > 0 ? 1 : 0));
    // Start at the earliest opening hour so no empty lead-in row is rendered.
    const start = Math.min(...(opens.length ? opens : [9]));
    const end = Math.max(...(closes.length ? closes : [20]), start + 8);
    return { start: start * 60, end: end * 60 };
  }, [hours]);

  const hourMarks = useMemo(() => {
    const list: number[] = [];
    for (let m = gridStart.start; m <= gridStart.end; m += 60) list.push(m);
    return list;
  }, [gridStart]);

  const nowMinutes = (() => {
    const shifted = new Date(Date.now() + 9 * 3600_000);
    return shifted.getUTCHours() * 60 + shifted.getUTCMinutes();
  })();

  function showToast(tone: "ok" | "error", text: string) {
    setToast({ tone, text });
    setTimeout(() => setToast(null), 4200);
  }

  function navigateDate(delta: number) {
    let next = date;
    if (view === "day") next = addDaysKey(date, delta);
    else if (view === "week") next = addDaysKey(date, delta * 7);
    else {
      const { year, month } = parseDateKey(date);
      const moved = addMonths(year, month, delta);
      next = `${moved.year}-${String(moved.month).padStart(2, "0")}-01`;
    }
    pushState({ date: next });
  }

  function pushState(next: { view?: string; date?: string; staff?: string }) {
    const params = new URLSearchParams();
    params.set("view", next.view ?? view);
    params.set("date", next.date ?? date);
    const filter = next.staff ?? staffFilter;
    if (filter !== "all") params.set("staff", filter);
    router.push(`/app/calendar?${params.toString()}`);
  }

  async function runBookingAction(label: string, fn: () => Promise<{ ok: boolean; error?: string; message?: string }>, closeDetail = false) {
    setBusyAction(label);
    const result = await fn();
    setBusyAction(null);
    if (result.ok) {
      showToast("ok", result.message ?? "처리했습니다.");
      if (closeDetail) setSelected(null);
      startTransition(() => router.refresh());
    } else {
      showToast("error", result.error ?? "처리하지 못했습니다.");
    }
  }

  // ── Time grid ────────────────────────────────────────────────────────────
  const dayHours = (day: string) => {
    const weekday = new Date(`${day}T00:00:00+09:00`).getDay();
    const row = hours.find((hour) => hour.weekday === weekday);
    const holiday = holidays.find((item) => item.date === day);
    return { row, holiday };
  };

  function BookBlock({ booking, style, compact = false }: { booking: CalendarBooking; style: React.CSSProperties; compact?: boolean }) {
    const meta = BOOKING_STATUS_META[booking.status as keyof typeof BOOKING_STATUS_META];
    const inactive = booking.status === "CANCELLED" || booking.status === "NO_SHOW";
    return (
      <button
        type="button"
        draggable={!inactive}
        onDragStart={(event) => {
          setDragId(booking.id);
          event.dataTransfer.setData("text/plain", booking.id);
          event.dataTransfer.effectAllowed = "move";
        }}
        onDragEnd={() => setDragId(null)}
        onClick={(event) => {
          event.stopPropagation();
          setSelected(booking);
        }}
        style={{ ...style, borderLeftColor: booking.staffColor }}
        className={cn(
          "group absolute overflow-hidden rounded-md border border-l-[3px] border-[var(--line)] bg-[var(--surface)] px-1.5 py-1 text-left shadow-[0_1px_2px_rgba(16,24,40,0.06)] transition-shadow hover:shadow-md",
          inactive && "opacity-55 line-through decoration-[var(--line-strong)]",
          dragId === booking.id && "opacity-40",
          booking.status === "COMPLETED" && "bg-emerald-50/60 dark:bg-emerald-500/5",
          booking.status === "PENDING" && "bg-amber-50/60 dark:bg-amber-500/5",
          booking.status === "NO_SHOW" && "bg-rose-50/60 dark:bg-rose-500/5",
        )}
      >
        <div className="flex items-center gap-1">
          <span className="text-[10px] font-semibold tabular-nums text-[var(--ink-soft)]">{timeLabel(booking.startAt)}</span>
          <span className={cn("h-1 w-1 rounded-full", meta.dot)} />
          {!compact ? <span className="truncate text-[11.5px] font-semibold text-[var(--ink)]">{booking.customerName}</span> : null}
        </div>
        <p className="truncate text-[10.5px] leading-tight text-[var(--muted)]">{booking.serviceName}</p>
        {compact ? <p className="truncate text-[10px] text-[var(--ink-soft)]">{booking.customerName}</p> : null}
      </button>
    );
  }

  function DayGrid() {
    const height = ((gridStart.end - gridStart.start) / 60) * HOUR_PX;
    const { row, holiday } = dayHours(date);

    return (
      <div className="card overflow-hidden">
        <div className="flex border-b border-[var(--line)] bg-[var(--surface-2)]">
          <div className="w-14 shrink-0 border-r border-[var(--line)] py-2 text-center text-[10px] font-medium text-[var(--muted)]">시간</div>
          {visibleStaff.map((member) => (
            <div key={member.id} className="flex-1 border-r border-[var(--line)] px-3 py-2 last:border-r-0">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full" style={{ background: member.color }} />
                <span className="text-[12.5px] font-semibold text-[var(--ink)]">{member.name}</span>
                {member.title ? <span className="text-[10.5px] text-[var(--muted)]">{member.title}</span> : null}
                <span className="ml-auto text-[10.5px] tabular-nums text-[var(--muted)]">
                  {bookings.filter((booking) => localDate(booking.startAt) === date && booking.staffId === member.id && booking.status !== "CANCELLED").length}건
                </span>
              </div>
            </div>
          ))}
        </div>

        <div className="relative overflow-x-auto">
          <div className="flex min-w-[520px]">
            <div className="w-14 shrink-0 border-r border-[var(--line)]" style={{ height }}>
              {hourMarks.map((minutes) => (
                <div key={minutes} className="relative top-0 pr-1 text-right text-[10.5px] leading-none tabular-nums text-[var(--muted)]" style={{ height: HOUR_PX }}>
                  {String(Math.floor(minutes / 60)).padStart(2, "0")}:00
                </div>
              ))}
            </div>

            <div className="relative flex flex-1" style={{ height }}>
              {hourMarks.map((minutes) => (
                <div key={minutes} className="pointer-events-none absolute inset-x-0 border-t border-[var(--line)]" style={{ top: ((minutes - gridStart.start) / 60) * HOUR_PX }} />
              ))}

              {visibleStaff.map((member) => {
                const columnBookings = bookings.filter((booking) => localDate(booking.startAt) === date && booking.staffId === member.id);
                return (
                  <div
                    key={member.id}
                    className={cn("relative flex-1 border-r border-[var(--line)] last:border-r-0", dropHint === member.id && "bg-[var(--brand-soft)]/60")}
                    onDragOver={(event) => {
                      if (!dragId) return;
                      event.preventDefault();
                      setDropHint(member.id);
                    }}
                    onDragLeave={() => setDropHint(null)}
                    onDrop={(event) => {
                      event.preventDefault();
                      const rect = event.currentTarget.getBoundingClientRect();
                      const relative = event.clientY - rect.top;
                      const minutes = Math.max(gridStart.start, gridStart.start + Math.round(relative / (HOUR_PX / 60) / 15) * 15);
                      const bookingId = event.dataTransfer.getData("text/plain") || dragId;
                      setDropHint(null);
                      setDragId(null);
                      if (!bookingId) return;
                      const time = `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
                      runBookingAction("move", () => moveBookingAction({ bookingId, date, time, staffId: member.id }));
                    }}
                    onClick={(event) => {
                      const rect = event.currentTarget.getBoundingClientRect();
                      const relative = event.clientY - rect.top;
                      const minutes = Math.round((gridStart.start + relative / (HOUR_PX / 60)) / 30) * 30;
                      const time = `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
                      setCreateState({ date, time, staffId: member.id });
                    }}
                  >
                    {Array.from({ length: (gridStart.end - gridStart.start) / 60 }, (_, index) => (
                      <div key={index} className="border-b border-dashed border-[var(--line)]/70" style={{ height: HOUR_PX }} />
                    ))}

                    {columnBookings.map((booking) => {
                      const start = minutesOf(booking.startAt);
                      const end = minutesOf(booking.endAt);
                      const top = ((start - gridStart.start) / 60) * HOUR_PX;
                      const height = Math.max(26, ((end - start) / 60) * HOUR_PX - 2);
                      return (
                        <BookBlock
                          key={booking.id}
                          booking={booking}
                          style={{ top, height, left: 3, right: 3 }}
                        />
                      );
                    })}
                  </div>
                );
              })}

              {date === todayKey() && nowMinutes > gridStart.start && nowMinutes < gridStart.end ? (
                <div className="pointer-events-none absolute inset-x-0 z-20 flex items-center" style={{ top: ((nowMinutes - gridStart.start) / 60) * HOUR_PX }}>
                  <span className="ml-14 h-1.5 w-1.5 rounded-full bg-rose-500" />
                  <span className="h-px flex-1 bg-rose-500/60" />
                </div>
              ) : null}

              {row?.isClosed || holiday ? (
                <div className="absolute inset-0 flex items-center justify-center bg-[var(--bg)]/70 backdrop-blur-[1px]">
                  <div className="rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 py-3 text-center">
                    <p className="text-[13px] font-semibold text-[var(--ink)]">{holiday ? holiday.reason : "휴무일"}</p>
                    <p className="mt-0.5 text-[11.5px] text-[var(--muted)]">이 날은 예약을 받지 않습니다.</p>
                  </div>
                </div>
              ) : null}
            </div>
          </div>

          {staff.length > 1 ? (
            <div className="flex items-center gap-2 border-t border-[var(--line)] bg-[var(--surface-2)] px-3 py-1.5 text-[10.5px] text-[var(--muted)]">
              <GripVertical size={12} /> 예약 블록을 다른 담당자 컬럼으로 끌어 옮길 수 있습니다. 빈 시간을 클릭하면 예약이 등록됩니다.
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  function WeekGrid() {
    const height = ((gridStart.end - gridStart.start) / 60) * HOUR_PX;
    const today = todayKey();
    return (
      <div className="card overflow-hidden">
        <div className="grid border-b border-[var(--line)] bg-[var(--surface-2)]" style={{ gridTemplateColumns: "56px repeat(7, minmax(0,1fr))" }}>
          <div className="border-r border-[var(--line)] px-1 py-2 text-center text-[10px] text-[var(--muted)]">시간</div>
          {days.map((day) => {
            const { holiday, row } = dayHours(day);
            const count = bookings.filter((booking) => localDate(booking.startAt) === day && booking.status !== "CANCELLED").length;
            return (
              <button
                key={day}
                type="button"
                onClick={() => pushState({ view: "day", date: day })}
                className={cn(
                  "border-r border-[var(--line)] px-2 py-1.5 text-center transition-colors last:border-r-0 hover:bg-[var(--surface)]",
                  day === today && "bg-[var(--brand-soft)]/60",
                )}
              >
                <p className="text-[10.5px] font-medium text-[var(--muted)]">{weekdayKo(new Date(`${day}T00:00:00+09:00`).getDay())}</p>
                <p className={cn("text-[13px] font-semibold tabular-nums", day === today ? "text-[var(--brand)]" : "text-[var(--ink)]")}>{Number(day.slice(8))}</p>
                <p className="text-[9.5px] text-[var(--muted)]">{holiday || row?.isClosed ? "휴무" : `${count}건`}</p>
              </button>
            );
          })}
        </div>

        <div className="relative overflow-x-auto">
          <div className="grid min-w-[760px]" style={{ gridTemplateColumns: "56px repeat(7, minmax(0,1fr))", height }}>
            <div className="border-r border-[var(--line)]">
              {hourMarks.map((minutes) => (
                <div key={minutes} className="relative top-0 pr-1 text-right text-[10.5px] leading-none tabular-nums text-[var(--muted)]" style={{ height: HOUR_PX }}>
                  {String(Math.floor(minutes / 60)).padStart(2, "0")}:00
                </div>
              ))}
            </div>
            {days.map((day) => {
              const dayBookings = bookings.filter((booking) => localDate(booking.startAt) === day);
              const lanes = new Map<string, number>();
              const laneEnds: number[] = [];
              const ordered = [...dayBookings].sort((a, b) => a.startAt.localeCompare(b.startAt));
              for (const booking of ordered) {
                const start = minutesOf(booking.startAt);
                const end = minutesOf(booking.endAt);
                let lane = laneEnds.findIndex((value) => value <= start);
                if (lane === -1) {
                  lane = laneEnds.length;
                  laneEnds.push(end);
                } else {
                  laneEnds[lane] = end;
                }
                lanes.set(booking.id, lane);
              }
              const laneCount = Math.max(1, laneEnds.length);
              const { holiday, row } = dayHours(day);
              return (
                <div
                  key={day}
                  className="relative border-r border-[var(--line)] last:border-r-0"
                  onClick={(event) => {
                    if (holiday || row?.isClosed) return;
                    const rect = event.currentTarget.getBoundingClientRect();
                    const minutes = Math.round((gridStart.start + (event.clientY - rect.top) / (HOUR_PX / 60)) / 30) * 30;
                    setCreateState({ date: day, time: `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`, staffId: "" });
                  }}
                >
                  {hourMarks.map((minutes) => (
                    <div key={minutes} className="border-b border-dashed border-[var(--line)]/70" style={{ height: HOUR_PX }} />
                  ))}
                  {holiday || row?.isClosed ? (
                    <div className="absolute inset-0 bg-[repeating-linear-gradient(45deg,var(--surface-2),var(--surface-2)_8px,transparent_8px,transparent_16px)]" />
                  ) : null}
                  {dayBookings.map((booking) => {
                    const start = minutesOf(booking.startAt);
                    const end = minutesOf(booking.endAt);
                    const top = ((start - gridStart.start) / 60) * HOUR_PX;
                    const blockHeight = Math.max(22, ((end - start) / 60) * HOUR_PX - 2);
                    const lane = lanes.get(booking.id) ?? 0;
                    const widthPct = 100 / laneCount;
                    return (
                      <BookBlock
                        key={booking.id}
                        booking={booking}
                        compact={widthPct < 60}
                        style={{
                          top,
                          height: blockHeight,
                          left: `calc(${lane * widthPct}% + 2px)`,
                          width: `calc(${widthPct}% - 4px)`,
                        }}
                      />
                    );
                  })}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    );
  }

  function MonthGrid() {
    const today = todayKey();
    const { year, month } = parseDateKey(date);
    const weeks: string[][] = [];
    for (let i = 0; i < days.length; i += 7) weeks.push(days.slice(i, i + 7));

    return (
      <div className="card overflow-hidden">
        <div className="grid grid-cols-7 border-b border-[var(--line)] bg-[var(--surface-2)]">
          {["일", "월", "화", "수", "목", "금", "토"].map((label) => (
            <div key={label} className="px-2 py-2 text-center text-[10.5px] font-medium text-[var(--muted)]">
              {label}
            </div>
          ))}
        </div>
        <div>
          {weeks.map((week) => (
            <div key={week[0]} className="grid grid-cols-7 border-b border-[var(--line)] last:border-b-0">
              {week.map((day) => {
                const dayBookings = bookings.filter((booking) => localDate(booking.startAt) === day && booking.status !== "CANCELLED");
                const revenue = dayBookings.filter((booking) => booking.status === "COMPLETED").reduce((sum, booking) => sum + booking.price, 0);
                const inMonth = Number(day.slice(5, 7)) === month;
                const { holiday, row } = dayHours(day);
                return (
                  <button
                    key={day}
                    type="button"
                    onClick={() => pushState({ view: "day", date: day })}
                    className={cn(
                      "min-h-[104px] border-r border-[var(--line)] p-2 text-left transition-colors last:border-r-0 hover:bg-[var(--surface-2)]",
                      !inMonth && "bg-[var(--bg)]/60",
                      day === today && "bg-[var(--brand-soft)]/40",
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span className={cn("text-[12px] font-semibold tabular-nums", day === today ? "text-[var(--brand)]" : inMonth ? "text-[var(--ink)]" : "text-[var(--muted)]")}>
                        {Number(day.slice(8))}
                      </span>
                      {holiday || row?.isClosed ? <span className="text-[9px] text-[var(--muted)]">휴무</span> : null}
                      {dayBookings.length > 0 ? <span className="rounded bg-[var(--surface-2)] px-1 text-[9.5px] font-medium text-[var(--ink-soft)]">{dayBookings.length}</span> : null}
                    </div>
                    <div className="mt-1 space-y-0.5">
                      {dayBookings.slice(0, 3).map((booking) => (
                        <div key={booking.id} className="flex items-center gap-1">
                          <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: booking.staffColor }} />
                          <span className="truncate text-[10px] text-[var(--ink-soft)]">
                            {timeLabel(booking.startAt)} {booking.customerName}
                          </span>
                        </div>
                      ))}
                      {dayBookings.length > 3 ? <p className="text-[9.5px] text-[var(--muted)]">+{dayBookings.length - 3}건</p> : null}
                    </div>
                    {revenue > 0 ? <p className="mt-1 text-[9.5px] font-medium tabular-nums text-[var(--muted)]">{formatCurrency(revenue)}</p> : null}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    );
  }

  const rangeLabel = (() => {
    if (view === "day") return formatDateLongKo(date);
    if (view === "week") return `${formatDateKo(days[0])} – ${formatDateKo(days[6])}`;
    const { year, month } = parseDateKey(date);
    return formatMonthKo(year, month);
  })();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <div className="flex items-center rounded-lg border border-[var(--line)] bg-[var(--surface)]">
            <button type="button" onClick={() => navigateDate(-1)} className="flex h-8 w-8 items-center justify-center text-[var(--muted)] hover:text-[var(--ink)]" aria-label="이전">
              <ChevronLeft size={16} />
            </button>
            <button type="button" onClick={() => pushState({ date: todayKey() })} className="h-8 border-x border-[var(--line)] px-2.5 text-[11.5px] font-medium text-[var(--ink-soft)] hover:bg-[var(--surface-2)]">
              오늘
            </button>
            <button type="button" onClick={() => navigateDate(1)} className="flex h-8 w-8 items-center justify-center text-[var(--muted)] hover:text-[var(--ink)]" aria-label="다음">
              <ChevronRight size={16} />
            </button>
          </div>
          <h2 className="text-[16px] font-bold tracking-[-0.02em] text-[var(--ink)]">{rangeLabel}</h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded-lg border border-[var(--line)] bg-[var(--surface)] p-0.5">
            {(["day", "week", "month"] as const).map((option) => (
              <button
                key={option}
                type="button"
                onClick={() => pushState({ view: option })}
                className={cn(
                  "h-7 rounded-md px-2.5 text-[11.5px] font-medium transition-colors",
                  view === option ? "bg-[var(--ink)] text-[var(--surface)]" : "text-[var(--muted)] hover:text-[var(--ink)]",
                )}
              >
                {option === "day" ? "일" : option === "week" ? "주" : "월"}
              </button>
            ))}
          </div>

          {staff.length > 1 ? (
            <Select
              value={staffFilter}
              onChange={(event) => {
                setStaffFilter(event.target.value);
                pushState({ staff: event.target.value });
              }}
              className="h-8 w-auto py-0 text-[11.5px]"
              aria-label="담당자 필터"
            >
              <option value="all">모든 담당자</option>
              {staff.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.name}
                </option>
              ))}
            </Select>
          ) : null}

          <Button size="sm" onClick={() => setCreateState({ date, time: "10:00", staffId: "" })}>
            <CalendarPlus size={14} /> 예약 등록
          </Button>
        </div>
      </div>

      {toast ? (
        <div
          className={cn(
            "flex items-center gap-2 rounded-lg border px-3 py-2 text-[12.5px]",
            toast.tone === "ok" ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300" : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300",
          )}
        >
          {toast.tone === "ok" ? <Check size={14} /> : <AlertCircle size={14} />}
          {toast.text}
        </div>
      ) : null}

      {view === "day" ? <DayGrid /> : view === "week" ? <WeekGrid /> : <MonthGrid />}

      {bookings.length === 0 && view !== "month" ? (
        <EmptyState
          icon={<CalendarPlus size={18} />}
          title="이 기간에 예약이 없습니다"
          description="예약 등록으로 직접 추가하거나, 고객 예약 페이지 링크를 공유해 보세요."
          action={
            <div className="flex gap-2">
              <Button size="sm" onClick={() => setCreateState({ date, time: "10:00", staffId: "" })}>
                <CalendarPlus size={14} /> 예약 등록
              </Button>
              <Link href={`/book/${tenantSlug}`} target="_blank" className="inline-flex h-8 items-center gap-1 rounded-lg border border-[var(--line-strong)] px-3 text-[13px] font-semibold text-[var(--ink)]">
                예약 페이지 <ExternalLink size={12} />
              </Link>
            </div>
          }
        />
      ) : null}

      {/* ── Booking detail ────────────────────────────────────────────── */}
      <Drawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? selected.customerName : ""}
        subtitle={selected ? `${selected.code} · ${CHANNEL_LABELS[selected.channel] ?? selected.channel}` : undefined}
        footer={
          selected ? (
            <div className="flex flex-wrap gap-2">
              {selected.status === "PENDING" ? (
                <Button size="sm" variant="secondary" onClick={() => runBookingAction("confirm", () => setBookingStatusAction(selected.id, "CONFIRMED"), true)} disabled={busyAction !== null}>
                  확정
                </Button>
              ) : null}
              {selected.status !== "COMPLETED" && selected.status !== "CANCELLED" ? (
                <Button size="sm" variant="success" onClick={() => runBookingAction("complete", () => setBookingStatusAction(selected.id, "COMPLETED"), true)} disabled={busyAction !== null}>
                  방문 완료
                </Button>
              ) : null}
              {selected.status !== "NO_SHOW" && selected.status !== "CANCELLED" ? (
                <Button size="sm" variant="secondary" onClick={() => runBookingAction("noshow", () => setBookingStatusAction(selected.id, "NO_SHOW"), true)} disabled={busyAction !== null}>
                  노쇼
                </Button>
              ) : null}
              {selected.status !== "CANCELLED" ? (
                <Button size="sm" variant="ghost" className="text-rose-600" onClick={() => runBookingAction("cancel", () => setBookingStatusAction(selected.id, "CANCELLED"), true)} disabled={busyAction !== null}>
                  취소
                </Button>
              ) : null}
            </div>
          ) : null
        }
      >
        {selected ? (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <Avatar name={selected.customerName} size={40} color={selected.staffColor} />
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-[14px] font-semibold text-[var(--ink)]">{selected.customerName}</p>
                  <Badge tone={BOOKING_STATUS_META[selected.status as keyof typeof BOOKING_STATUS_META]?.tone ?? "neutral"} dot={BOOKING_STATUS_META[selected.status as keyof typeof BOOKING_STATUS_META]?.dot}>
                    {BOOKING_STATUS_META[selected.status as keyof typeof BOOKING_STATUS_META]?.label ?? selected.status}
                  </Badge>
                </div>
                <p className="mt-0.5 flex items-center gap-1 text-[11.5px] text-[var(--muted)]">
                  <Phone size={11} /> {selected.customerPhone}
                </p>
              </div>
            </div>

            <dl className="space-y-2 rounded-xl border border-[var(--line)] bg-[var(--surface-2)] p-3 text-[12.5px]">
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">일시</dt>
                <dd className="font-medium text-[var(--ink)]">
                  {formatDateKo(new Date(selected.startAt))} {timeLabel(selected.startAt)}–{timeLabel(selected.endAt)}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">서비스</dt>
                <dd className="text-right font-medium text-[var(--ink)]">
                  {selected.serviceName}
                  <span className="ml-1 text-[11px] font-normal text-[var(--muted)]">{formatDuration(selected.durationMin)}</span>
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">담당</dt>
                <dd className="flex items-center gap-1.5 font-medium text-[var(--ink)]">
                  <span className="h-2 w-2 rounded-full" style={{ background: selected.staffColor }} />
                  {selected.staffName}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">금액</dt>
                <dd className="font-semibold text-[var(--ink)]">{formatCurrency(selected.price)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-[var(--muted)]">예약금</dt>
                <dd className="text-[var(--ink-soft)]">
                  {selected.depositAmount > 0 ? `${formatCurrency(selected.depositAmount)} · ${selected.paymentStatus === "PAID" ? "결제 완료" : selected.paymentStatus === "REFUNDED" ? "환불" : "미결제"}` : "없음"}
                </dd>
              </div>
              {selected.requestNote ? (
                <div className="border-t border-[var(--line)] pt-2">
                  <dt className="text-[var(--muted)]">고객 요청사항</dt>
                  <dd className="mt-0.5 whitespace-pre-wrap text-[var(--ink-soft)]">{selected.requestNote}</dd>
                </div>
              ) : null}
            </dl>

            <div className="grid grid-cols-2 gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => runBookingAction("sms", () => sendBookingMessageAction(selected.id, "CONFIRM"))}
                disabled={busyAction !== null}
              >
                <BellRing size={13} /> 확정 안내 발송
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => runBookingAction("sms2", () => sendBookingMessageAction(selected.id, "REMINDER"))}
                disabled={busyAction !== null}
              >
                <BellRing size={13} /> 리마인더 발송
              </Button>
            </div>

            <RescheduleForm booking={selected} onDone={(message) => { showToast("ok", message); setSelected(null); startTransition(() => router.refresh()); }} onError={(message) => showToast("error", message)} />

            <MemoForm booking={selected} onDone={(message) => showToast("ok", message)} onError={(message) => showToast("error", message)} />

            <Link href={`/app/customers/${selected.customerId}`} className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--brand)] hover:underline">
              고객 360 프로필 보기 <ExternalLink size={11} />
            </Link>

            {pending ? <p className="text-[11px] text-[var(--muted)]">저장 중…</p> : null}
          </div>
        ) : null}
      </Drawer>

      <CreateBookingModal
        state={createState}
        onClose={() => setCreateState(null)}
        staff={staff}
        services={services}
        customers={customers}
        onCreated={(message) => {
          showToast("ok", message);
          setCreateState(null);
          startTransition(() => router.refresh());
        }}
        onError={(message) => showToast("error", message)}
      />
    </div>
  );
}

function RescheduleForm({ booking, onDone, onError }: { booking: CalendarBooking; onDone: (message: string) => void; onError: (message: string) => void }) {
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState(localDate(booking.startAt));
  const [time, setTime] = useState(timeLabel(booking.startAt));
  const [pending, setPending] = useState(false);

  if (!open) {
    return (
      <Button size="sm" variant="secondary" className="w-full" onClick={() => setOpen(true)}>
        <Clock size={13} /> 시간 변경
      </Button>
    );
  }

  return (
    <div className="rounded-xl border border-[var(--line)] p-3">
      <p className="mb-2 text-[12px] font-semibold text-[var(--ink)]">시간 변경</p>
      <div className="grid grid-cols-2 gap-2">
        <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        <Input type="time" step={600} value={time} onChange={(event) => setTime(event.target.value)} />
      </div>
      <div className="mt-2 flex gap-2">
        <Button
          size="sm"
          disabled={pending}
          onClick={async () => {
            setPending(true);
            const result = await rescheduleBookingAction({ bookingId: booking.id, date, time });
            setPending(false);
            if (result.ok) onDone(result.message ?? "변경했습니다.");
            else onError(result.error ?? "변경하지 못했습니다.");
          }}
        >
          {pending ? <LoaderCircle size={13} className="animate-spin" /> : null} 저장
        </Button>
        <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
          닫기
        </Button>
      </div>
    </div>
  );
}

function MemoForm({ booking, onDone, onError }: { booking: CalendarBooking; onDone: (message: string) => void; onError: (message: string) => void }) {
  const [memo, setMemo] = useState("");
  const [pending, setPending] = useState(false);
  return (
    <div>
      <Label htmlFor="internal-memo" hint="매장 내부용">
        내부 메모
      </Label>
      <Textarea id="internal-memo" value={memo} onChange={(event) => setMemo(event.target.value)} placeholder="예: 두피 민감, 향료 없는 제품 사용" className="min-h-[64px] text-[12.5px]" />
      <Button
        size="sm"
        variant="secondary"
        className="mt-2"
        disabled={pending || memo.trim().length === 0}
        onClick={async () => {
          setPending(true);
          const result = await updateBookingMemoAction(booking.id, memo);
          setPending(false);
          if (result.ok) onDone(result.message ?? "저장했습니다.");
          else onError(result.error ?? "저장하지 못했습니다.");
        }}
      >
        {pending ? <LoaderCircle size={13} className="animate-spin" /> : null} 메모 저장
      </Button>
    </div>
  );
}

function CreateBookingModal({
  state,
  onClose,
  staff,
  services,
  customers,
  onCreated,
  onError,
}: {
  state: { date: string; time: string; staffId: string } | null;
  onClose: () => void;
  staff: CalendarStaff[];
  services: CalendarService[];
  customers: { id: string; name: string; phone: string }[];
  onCreated: (message: string) => void;
  onError: (message: string) => void;
}) {
  const [date, setDate] = useState(state?.date ?? "");
  const [time, setTime] = useState(state?.time ?? "10:00");
  const [serviceId, setServiceId] = useState(services[0]?.id ?? "");
  const [staffId, setStaffId] = useState(state?.staffId ?? "");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [note, setNote] = useState("");
  const [sendConfirm, setSendConfirm] = useState(true);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Reset the form whenever a new slot is opened.
  const stateKey = state ? `${state.date}-${state.time}-${state.staffId}` : "";
  useEffect(() => {
    if (!state) return;
    setDate(state.date);
    setTime(state.time);
    setStaffId(state.staffId);
    setError(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateKey]);

  if (!state) return null;
  const service = services.find((item) => item.id === serviceId);

  return (
    <Modal
      open={Boolean(state)}
      onClose={onClose}
      title="예약 등록"
      description="전화·방문·소개로 들어온 예약을 직접 등록합니다."
      footer={
        <div className="flex w-full items-center justify-between gap-2">
          <label className="flex items-center gap-1.5 text-[11.5px] text-[var(--muted)]">
            <input type="checkbox" checked={sendConfirm} onChange={(event) => setSendConfirm(event.target.checked)} className="h-3.5 w-3.5 rounded border-[var(--line-strong)]" />
            확정 알림톡 발송
          </label>
          <div className="flex gap-2">
            <Button variant="ghost" size="sm" onClick={onClose}>
              취소
            </Button>
            <Button
              size="sm"
              disabled={pending}
              onClick={async () => {
                setError(null);
                if (!serviceId) return setError("서비스를 선택해 주세요.");
                setPending(true);
                const result = await createBookingAction({
                  serviceId,
                  staffId: staffId || null,
                  date,
                  time,
                  customerName: name,
                  customerPhone: phone,
                  requestNote: note,
                  channel: "ADMIN",
                  sendConfirmation: sendConfirm,
                });
                setPending(false);
                if (result.ok) {
                  onCreated(`예약이 등록되었습니다 · ${result.code}`);
                  setName("");
                  setPhone("");
                  setNote("");
                } else {
                  setError(result.error ?? "등록하지 못했습니다.");
                  onError(result.error ?? "등록하지 못했습니다.");
                }
              }}
            >
              {pending ? <LoaderCircle size={14} className="animate-spin" /> : null} 예약 등록
            </Button>
          </div>
        </div>
      }
    >
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label>날짜</Label>
            <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
          </div>
          <div>
            <Label>시작 시간</Label>
            <Input type="time" step={600} value={time} onChange={(event) => setTime(event.target.value)} />
          </div>
        </div>

        <div>
          <Label>서비스</Label>
          <Select value={serviceId} onChange={(event) => setServiceId(event.target.value)}>
            {services.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} · {formatCurrency(item.price)} · {formatDuration(item.durationMin)}
              </option>
            ))}
          </Select>
        </div>

        <div>
          <Label>담당자</Label>
          <Select value={staffId} onChange={(event) => setStaffId(event.target.value)}>
            <option value="">자동 배정</option>
            {staff.map((member) => (
              <option key={member.id} value={member.id}>
                {member.name}
                {member.title ? ` · ${member.title}` : ""}
              </option>
            ))}
          </Select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label>고객 이름</Label>
            <Input value={name} onChange={(event) => setName(event.target.value)} placeholder="홍길동" list="calendar-customer-names" />
            <datalist id="calendar-customer-names">
              {customers.slice(0, 200).map((customer) => (
                <option key={customer.id} value={customer.name}>
                  {customer.phone}
                </option>
              ))}
            </datalist>
          </div>
          <div>
            <Label>연락처</Label>
            <Input value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="010-1234-5678" />
          </div>
        </div>

        <div>
          <Label hint="선택">요청사항</Label>
          <Textarea value={note} onChange={(event) => setNote(event.target.value)} className="min-h-[64px] text-[12.5px]" placeholder="예: 조용한 자리, 시술 전 상담 희망" />
        </div>

        {service ? (
          <p className="rounded-lg bg-[var(--surface-2)] px-3 py-2 text-[11.5px] text-[var(--muted)]">
            {formatDateKo(date)} {time} · {service.name} ({formatDuration(service.durationMin)}) · {formatCurrency(service.price)}
          </p>
        ) : null}

        {error ? <p className="text-[12px] text-rose-600">{error}</p> : null}
      </div>
    </Modal>
  );
}
