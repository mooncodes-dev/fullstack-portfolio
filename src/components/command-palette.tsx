"use client";

import { CalendarCheck, CornerDownLeft, LoaderCircle, Search, User, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { cn } from "@/components/ui";

type SearchResults = {
  customers: { id: string; name: string; phone: string; tags: string; lastVisitAt: string | null }[];
  bookings: { id: string; code: string; customerName: string; serviceName: string; startAt: string; status: string }[];
};

const QUICK_LINKS = [
  { href: "/app/dashboard", label: "대시보드" },
  { href: "/app/calendar", label: "캘린더" },
  { href: "/app/bookings", label: "예약 관리" },
  { href: "/app/customers", label: "고객 목록" },
  { href: "/app/crm", label: "CRM 파이프라인" },
  { href: "/app/assistant", label: "AI 상담 로그" },
  { href: "/app/analytics", label: "매출 분석" },
  { href: "/app/settings", label: "매장 설정" },
];

export function CommandPalette({ open, onClose, tenantSlug }: { open: boolean; onClose: () => void; tenantSlug: string }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<SearchResults>({ customers: [], bookings: [] });
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 30);
    } else {
      setQuery("");
      setResults({ customers: [], bookings: [] });
    }
  }, [open]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    if (open) window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const search = useCallback(async (value: string) => {
    if (value.trim().length < 1) {
      setResults({ customers: [], bookings: [] });
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`/api/search?q=${encodeURIComponent(value.trim())}`);
      if (response.ok) {
        const data = (await response.json()) as SearchResults;
        setResults({ customers: data.customers ?? [], bookings: data.bookings ?? [] });
      }
    } catch {
      // silent: the palette simply shows no results
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => search(query), 220);
    return () => clearTimeout(timer);
  }, [query, search]);

  if (!open) return null;

  const links = QUICK_LINKS.filter((link) => link.label.includes(query.trim()));

  function go(href: string) {
    onClose();
    router.push(href);
  }

  return (
    <div className="fixed inset-0 z-[70] flex items-start justify-center px-4 pt-[12vh]">
      <button type="button" aria-label="검색 닫기" className="absolute inset-0 bg-slate-950/40 backdrop-blur-[2px]" onClick={onClose} />
      <div className="relative w-full max-w-[560px] overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--elevated)] shadow-2xl shadow-black/20">
        <div className="flex items-center gap-2 border-b border-[var(--line)] px-4">
          <Search size={16} className="text-[var(--muted)]" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="고객 이름, 연락처, 예약번호로 검색"
            className="h-12 flex-1 bg-transparent text-[14px] text-[var(--ink)] outline-none placeholder:text-[var(--muted)]"
          />
          {loading ? <LoaderCircle size={15} className="animate-spin text-[var(--muted)]" /> : null}
          <button type="button" onClick={onClose} className="rounded p-1 text-[var(--muted)] hover:bg-[var(--surface-2)]" aria-label="닫기">
            <X size={15} />
          </button>
        </div>

        <div className="scrollbar-thin max-h-[420px] overflow-y-auto p-2">
          {results.customers.length > 0 ? (
            <div className="mb-2">
              <p className="px-2 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">고객</p>
              {results.customers.map((customer) => (
                <button
                  key={customer.id}
                  type="button"
                  onClick={() => go(`/app/customers/${customer.id}`)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-left hover:bg-[var(--surface-2)]"
                >
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[var(--surface-2)] text-[var(--muted)]">
                    <User size={14} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] font-medium text-[var(--ink)]">
                      {customer.name}
                      {customer.tags ? <span className="ml-1.5 text-[10.5px] text-[var(--brand)]">{customer.tags.split(",")[0]}</span> : null}
                    </span>
                    <span className="block text-[11px] text-[var(--muted)]">{customer.phone}</span>
                  </span>
                  <CornerDownLeft size={13} className="text-[var(--muted)]" />
                </button>
              ))}
            </div>
          ) : null}

          {results.bookings.length > 0 ? (
            <div className="mb-2">
              <p className="px-2 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">예약</p>
              {results.bookings.map((booking) => (
                <button
                  key={booking.id}
                  type="button"
                  onClick={() => go(`/app/bookings?q=${booking.code}`)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-left hover:bg-[var(--surface-2)]"
                >
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[var(--surface-2)] text-[var(--muted)]">
                    <CalendarCheck size={14} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] font-medium text-[var(--ink)]">
                      {booking.customerName} · {booking.serviceName}
                    </span>
                    <span className="block text-[11px] text-[var(--muted)]">
                      {booking.code} · {new Date(booking.startAt).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                    </span>
                  </span>
                  <CornerDownLeft size={13} className="text-[var(--muted)]" />
                </button>
              ))}
            </div>
          ) : null}

          {links.length > 0 ? (
            <div>
              <p className="px-2 py-1 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">바로가기</p>
              {links.map((link) => (
                <button
                  key={link.href}
                  type="button"
                  onClick={() => go(link.href)}
                  className="flex w-full items-center justify-between rounded-lg px-2 py-2 text-left text-[13px] text-[var(--ink-soft)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]"
                >
                  {link.label}
                  <CornerDownLeft size={13} className="text-[var(--muted)]" />
                </button>
              ))}
            </div>
          ) : null}

          {query && !loading && results.customers.length === 0 && results.bookings.length === 0 && links.length === 0 ? (
            <p className="px-3 py-6 text-center text-[12.5px] text-[var(--muted)]">&lsquo;{query}&rsquo;에 대한 결과가 없습니다.</p>
          ) : null}

          <div className={cn("mt-2 border-t border-[var(--line)] px-2 pt-2 text-[10.5px] text-[var(--muted)]", !query && "mt-0 border-t-0 pt-0")}>
            <span className="hidden sm:inline">Enter로 이동 · Esc로 닫기 · </span>
            <a href={`/book/${tenantSlug}`} target="_blank" rel="noreferrer" className="text-[var(--brand)] hover:underline">
              고객 예약 페이지 열기
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
