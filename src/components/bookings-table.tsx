"use client";

import { BellRing, Check, CircleSlash, LoaderCircle, MoreHorizontal, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { sendBookingMessageAction, setBookingStatusAction } from "@/app/actions/booking";
import { Badge, Button, cn } from "@/components/ui";
import { BOOKING_STATUS_META, CHANNEL_LABELS } from "@/lib/constants";
import { formatCurrency } from "@/lib/format";

export type BookingRow = {
  id: string;
  code: string;
  startAt: string;
  endAt: string;
  status: string;
  channel: string;
  price: number;
  depositAmount: number;
  paymentStatus: string;
  customerId: string;
  customerName: string;
  customerPhone: string;
  serviceName: string;
  staffName: string;
  staffColor: string;
  dateLabel: string;
  timeLabel: string;
};

export function BookingsTable({ rows }: { rows: BookingRow[] }) {
  const router = useRouter();
  const [openId, setOpenId] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [toast, setToast] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) setOpenId(null);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(timer);
  }, [toast]);

  async function act(label: string, fn: () => Promise<{ ok: boolean; error?: string; message?: string }>) {
    setBusy(label);
    const result = await fn();
    setBusy(null);
    setOpenId(null);
    setToast({ tone: result.ok ? "ok" : "error", text: result.ok ? result.message ?? "처리했습니다." : result.error ?? "처리하지 못했습니다." });
    if (result.ok) router.refresh();
  }

  return (
    <div className="relative">
      {toast ? (
        <div
          className={cn(
            "mb-3 flex items-center gap-2 rounded-lg border px-3 py-2 text-[12.5px]",
            toast.tone === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300"
              : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300",
          )}
        >
          {toast.text}
        </div>
      ) : null}

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left">
            <thead>
              <tr className="border-b border-[var(--line)] bg-[var(--surface-2)] text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                <th className="px-4 py-2.5">일시</th>
                <th className="px-4 py-2.5">고객</th>
                <th className="px-4 py-2.5">서비스</th>
                <th className="px-4 py-2.5">담당</th>
                <th className="px-4 py-2.5 text-right">금액</th>
                <th className="px-4 py-2.5">상태</th>
                <th className="px-4 py-2.5">채널</th>
                <th className="px-4 py-2.5 text-right">작업</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]">
              {rows.map((row) => {
                const meta = BOOKING_STATUS_META[row.status as keyof typeof BOOKING_STATUS_META];
                return (
                  <tr key={row.id} className="table-row-hover text-[12.5px]">
                    <td className="whitespace-nowrap px-4 py-2.5">
                      <p className="font-medium text-[var(--ink)]">{row.dateLabel}</p>
                      <p className="text-[11px] tabular-nums text-[var(--muted)]">
                        {row.timeLabel} · {row.code}
                      </p>
                    </td>
                    <td className="px-4 py-2.5">
                      <Link href={`/app/customers/${row.customerId}`} className="font-medium text-[var(--ink)] hover:text-[var(--brand)]">
                        {row.customerName}
                      </Link>
                      <p className="text-[11px] text-[var(--muted)]">{row.customerPhone}</p>
                    </td>
                    <td className="max-w-[180px] px-4 py-2.5">
                      <p className="truncate text-[var(--ink-soft)]">{row.serviceName}</p>
                      {row.depositAmount > 0 ? (
                        <p className="text-[10.5px] text-[var(--muted)]">예약금 {formatCurrency(row.depositAmount)} · {row.paymentStatus === "PAID" ? "결제" : row.paymentStatus === "REFUNDED" ? "환불" : "미결제"}</p>
                      ) : null}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5">
                      <span className="inline-flex items-center gap-1.5 text-[var(--ink-soft)]">
                        <span className="h-2 w-2 rounded-full" style={{ background: row.staffColor }} />
                        {row.staffName}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-right tabular-nums text-[var(--ink)]">{formatCurrency(row.price)}</td>
                    <td className="px-4 py-2.5">
                      <Badge tone={meta.tone} dot={meta.dot}>
                        {meta.label}
                      </Badge>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-[11.5px] text-[var(--muted)]">{CHANNEL_LABELS[row.channel] ?? row.channel}</td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="relative inline-block" ref={openId === row.id ? menuRef : undefined}>
                        <button
                          type="button"
                          onClick={() => setOpenId(openId === row.id ? null : row.id)}
                          className="flex h-7 w-7 items-center justify-center rounded-md text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]"
                          aria-label="작업 메뉴"
                        >
                          {busy && openId === row.id ? <LoaderCircle size={14} className="animate-spin" /> : <MoreHorizontal size={15} />}
                        </button>
                        {openId === row.id ? (
                          <div className="absolute right-0 z-30 mt-1 w-44 rounded-xl border border-[var(--line)] bg-[var(--elevated)] p-1 text-left shadow-lg">
                            {row.status === "PENDING" ? (
                              <button type="button" onClick={() => act(`confirm-${row.id}`, () => setBookingStatusAction(row.id, "CONFIRMED"))} className="menu-item">
                                <Check size={13} /> 예약 확정
                              </button>
                            ) : null}
                            {row.status !== "COMPLETED" && row.status !== "CANCELLED" ? (
                              <button type="button" onClick={() => act(`complete-${row.id}`, () => setBookingStatusAction(row.id, "COMPLETED"))} className="menu-item">
                                <Check size={13} /> 방문 완료
                              </button>
                            ) : null}
                            {row.status !== "NO_SHOW" && row.status !== "CANCELLED" ? (
                              <button type="button" onClick={() => act(`noshow-${row.id}`, () => setBookingStatusAction(row.id, "NO_SHOW"))} className="menu-item">
                                <CircleSlash size={13} /> 노쇼 처리
                              </button>
                            ) : null}
                            <button type="button" onClick={() => act(`sms-${row.id}`, () => sendBookingMessageAction(row.id, "REMINDER"))} className="menu-item">
                              <BellRing size={13} /> 리마인더 발송
                            </button>
                            {row.status !== "CANCELLED" ? (
                              <button type="button" onClick={() => act(`cancel-${row.id}`, () => setBookingStatusAction(row.id, "CANCELLED"))} className="menu-item text-rose-600">
                                <X size={13} /> 예약 취소
                              </button>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                );
              })}
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-[12.5px] text-[var(--muted)]">
                    조건에 맞는 예약이 없습니다.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
