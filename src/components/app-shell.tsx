"use client";

import {
  Bell,
  CalendarCheck,
  CalendarDays,
  ChartColumn,
  ChevronDown,
  Columns3,
  ExternalLink,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Scissors,
  Search,
  Settings,
  Sparkles,
  UserCog,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { logoutAction, switchTenantAction } from "@/app/actions/session";
import { CommandPalette } from "@/components/command-palette";
import { ThemeToggle } from "@/components/theme-toggle";
import { Avatar, cn } from "@/components/ui";
import { BUSINESS_TYPE_LABELS, ROLE_LABELS } from "@/lib/constants";

type ShellProps = {
  user: { name: string; email: string };
  tenant: { id: string; name: string; slug: string; businessType: string };
  role: string;
  tenants: { id: string; name: string; slug: string; role: string }[];
  badges: { tickets: number; handoffs: number };
  children: React.ReactNode;
};

const NAV = [
  {
    label: "운영",
    items: [
      { href: "/app/dashboard", label: "대시보드", icon: LayoutDashboard },
      { href: "/app/calendar", label: "캘린더", icon: CalendarDays },
      { href: "/app/bookings", label: "예약 관리", icon: CalendarCheck },
      { href: "/app/customers", label: "고객", icon: Users },
    ],
  },
  {
    label: "성장",
    items: [
      { href: "/app/crm", label: "CRM 파이프라인", icon: Columns3 },
      { href: "/app/assistant", label: "AI 상담", icon: MessageSquare, badgeKey: "handoffs" as const },
      { href: "/app/messages", label: "알림 · 리마인더", icon: Bell, badgeKey: "tickets" as const },
    ],
  },
  {
    label: "매장 관리",
    items: [
      { href: "/app/services", label: "서비스 · 가격", icon: Scissors },
      { href: "/app/team", label: "팀 · 근무표", icon: UserCog },
      { href: "/app/analytics", label: "매출 분석", icon: ChartColumn },
      { href: "/app/settings", label: "설정", icon: Settings },
    ],
  },
];

const TITLES: Record<string, string> = {
  "/app/dashboard": "대시보드",
  "/app/calendar": "스마트 캘린더",
  "/app/bookings": "예약 관리",
  "/app/customers": "고객",
  "/app/crm": "CRM 파이프라인",
  "/app/assistant": "AI 고객응대",
  "/app/messages": "알림 · 리마인더",
  "/app/services": "서비스 · 가격",
  "/app/team": "팀 · 근무표",
  "/app/analytics": "매출 · 운영 분석",
  "/app/settings": "매장 설정",
};

function titleFor(pathname: string): string {
  const exact = TITLES[pathname];
  if (exact) return exact;
  const match = Object.keys(TITLES)
    .filter((key) => pathname.startsWith(key))
    .sort((a, b) => b.length - a.length)[0];
  return match ? TITLES[match] : "ReserveFlow";
}

export function AppShell({ user, tenant, role, tenants, badges, children }: ShellProps) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [storeOpen, setStoreOpen] = useState(false);
  const [userOpen, setUserOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const storeRef = useRef<HTMLDivElement>(null);
  const userRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMobileOpen(false);
    setStoreOpen(false);
    setUserOpen(false);
  }, [pathname]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (storeRef.current && !storeRef.current.contains(event.target as Node)) setStoreOpen(false);
      if (userRef.current && !userRef.current.contains(event.target as Node)) setUserOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const showSettings = role === "OWNER" || role === "MANAGER";

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center gap-2 px-4">
        <Link href="/app/dashboard" className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--ink)] text-[var(--surface)]">
            <Sparkles size={15} strokeWidth={2.2} />
          </span>
          <span className="text-[15px] font-bold tracking-[-0.03em] text-[var(--ink)]">ReserveFlow</span>
          <span className="rounded border border-[var(--line)] px-1 py-0.5 text-[9px] font-semibold tracking-wide text-[var(--muted)]">AI</span>
        </Link>
      </div>

      <div className="px-3" ref={storeRef}>
        <button
          type="button"
          onClick={() => setStoreOpen((open) => !open)}
          aria-expanded={storeOpen}
          className="flex w-full items-center gap-2.5 rounded-xl border border-[var(--line)] bg-[var(--surface)] px-2.5 py-2 text-left transition-colors hover:border-[var(--line-strong)]"
        >
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--brand-soft)] text-[12px] font-bold text-[var(--brand-ink)]">
            {tenant.name.slice(0, 1)}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-semibold text-[var(--ink)]">{tenant.name}</span>
            <span className="block text-[11px] text-[var(--muted)]">
              {BUSINESS_TYPE_LABELS[tenant.businessType] ?? "매장"} · {ROLE_LABELS[role] ?? role}
            </span>
          </span>
          <ChevronDown size={14} className={cn("text-[var(--muted)] transition-transform", storeOpen && "rotate-180")} />
        </button>

        {storeOpen ? (
          <div className="absolute z-50 mt-1 w-[224px] overflow-hidden rounded-xl border border-[var(--line)] bg-[var(--elevated)] p-1 shadow-lg shadow-black/5">
            <p className="px-2 py-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">내 매장</p>
            {tenants.map((item) => (
              <form key={item.id} action={switchTenantAction}>
                <input type="hidden" name="tenantId" value={item.id} />
                <button
                  type="submit"
                  className={cn(
                    "flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-[12.5px] transition-colors hover:bg-[var(--surface-2)]",
                    item.id === tenant.id ? "font-semibold text-[var(--ink)]" : "text-[var(--ink-soft)]",
                  )}
                >
                  <span className="truncate">{item.name}</span>
                  {item.id === tenant.id ? <span className="text-[10px] text-[var(--brand)]">현재</span> : null}
                </button>
              </form>
            ))}
            <div className="my-1 h-px bg-[var(--line)]" />
            <Link href="/app/settings?tab=workspace" className="block rounded-lg px-2 py-1.5 text-[12.5px] text-[var(--ink-soft)] hover:bg-[var(--surface-2)]">
              매장 관리 · 새 매장 추가
            </Link>
          </div>
        ) : null}
      </div>

      <nav className="scrollbar-thin mt-4 flex-1 overflow-y-auto px-3 pb-4">
        {NAV.map((group) => {
          const items = group.items.filter((item) => item.href !== "/app/settings" || showSettings);
          return (
            <div key={group.label} className="mb-4">
              <p className="px-2 pb-1.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-[var(--muted)]">{group.label}</p>
              <div className="space-y-0.5">
                {items.map((item) => {
                  const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                  const Icon = item.icon;
                  const badge = "badgeKey" in item && item.badgeKey ? badges[item.badgeKey] : 0;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        "group flex h-9 items-center gap-2.5 rounded-lg px-2 text-[13px] transition-colors",
                        active
                          ? "bg-[var(--surface)] font-semibold text-[var(--ink)] shadow-[0_1px_2px_rgba(16,24,40,0.06)] ring-1 ring-[var(--line)]"
                          : "text-[var(--ink-soft)] hover:bg-[var(--surface)] hover:text-[var(--ink)]",
                      )}
                    >
                      <Icon size={16} strokeWidth={active ? 2.1 : 1.8} className={active ? "text-[var(--brand)]" : "text-[var(--muted)] group-hover:text-[var(--ink-soft)]"} />
                      <span className="flex-1 truncate">{item.label}</span>
                      {badge > 0 ? (
                        <span className="rounded-full bg-[var(--brand-soft)] px-1.5 text-[10px] font-semibold leading-4 text-[var(--brand-ink)]">{badge}</span>
                      ) : null}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="border-t border-[var(--line)] p-3">
        <Link
          href={`/book/${tenant.slug}`}
          target="_blank"
          className="flex items-center gap-2 rounded-lg px-2 py-2 text-[12px] text-[var(--muted)] transition-colors hover:bg-[var(--surface-2)] hover:text-[var(--ink)]"
        >
          <ExternalLink size={14} />
          고객 예약 페이지
        </Link>
        <div className="mt-1 flex items-center gap-2 rounded-lg px-2 py-2" ref={userRef}>
          <Avatar name={user.name} size={28} />
          <div className="min-w-0 flex-1">
            <p className="truncate text-[12.5px] font-semibold text-[var(--ink)]">{user.name}</p>
            <p className="truncate text-[10.5px] text-[var(--muted)]">{user.email}</p>
          </div>
          <div className="relative">
            <button
              type="button"
              onClick={() => setUserOpen((open) => !open)}
              aria-label="계정 메뉴"
              className="flex h-7 w-7 items-center justify-center rounded-md text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]"
            >
              <ChevronDown size={14} />
            </button>
            {userOpen ? (
              <div className="absolute bottom-9 right-0 z-50 w-44 rounded-xl border border-[var(--line)] bg-[var(--elevated)] p-1 shadow-lg shadow-black/5">
                <Link href="/app/settings" className="block rounded-lg px-2 py-1.5 text-[12.5px] text-[var(--ink-soft)] hover:bg-[var(--surface-2)]">
                  계정 · 매장 설정
                </Link>
                <form action={logoutAction}>
                  <button type="submit" className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-[12.5px] text-[var(--ink-soft)] hover:bg-[var(--surface-2)]">
                    <LogOut size={13} /> 로그아웃
                  </button>
                </form>
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-dvh bg-[var(--bg)]">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[248px] border-r border-[var(--line)] bg-[var(--surface-2)] lg:block">{sidebar}</aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button type="button" aria-label="닫기" onClick={() => setMobileOpen(false)} className="absolute inset-0 bg-black/40" />
          <div className="absolute inset-y-0 left-0 w-[280px] border-r border-[var(--line)] bg-[var(--surface-2)]">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 flex h-8 w-8 items-center justify-center rounded-lg text-[var(--muted)] hover:bg-[var(--surface)]"
              aria-label="메뉴 닫기"
            >
              <X size={18} />
            </button>
            {sidebar}
          </div>
        </div>
      ) : null}

      <div className="lg:pl-[248px]">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-[var(--line)] bg-[color-mix(in_srgb,var(--bg)_88%,transparent)] px-4 backdrop-blur-md lg:px-6">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--line)] text-[var(--ink-soft)] lg:hidden"
            aria-label="메뉴 열기"
          >
            <Menu size={17} />
          </button>
          <div className="flex min-w-0 items-center gap-2">
            <span className="hidden text-[12px] text-[var(--muted)] sm:block">{tenant.name}</span>
            <span className="hidden text-[12px] text-[var(--line-strong)] sm:block">/</span>
            <h1 className="truncate text-[14px] font-semibold tracking-[-0.02em] text-[var(--ink)]">{titleFor(pathname)}</h1>
          </div>

          <div className="ml-auto flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              className="flex h-8 items-center gap-2 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 text-[12px] text-[var(--muted)] transition-colors hover:border-[var(--line-strong)] hover:text-[var(--ink)]"
            >
              <Search size={14} />
              <span className="hidden sm:block">검색</span>
              <kbd className="hidden rounded border border-[var(--line)] bg-[var(--surface-2)] px-1 text-[10px] text-[var(--muted)] sm:block">⌘K</kbd>
            </button>
            <Link
              href="/app/assistant"
              className="relative flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--surface)] text-[var(--muted)] transition-colors hover:text-[var(--ink)]"
              aria-label="AI 상담 알림"
            >
              <Bell size={15} />
              {badges.handoffs > 0 ? <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-rose-500" /> : null}
            </Link>
            <ThemeToggle />
            <div className="hidden h-6 w-px bg-[var(--line)] sm:block" />
            <span className="hidden items-center gap-1.5 sm:flex">
              <Avatar name={user.name} size={26} />
              <span className="text-[12.5px] font-medium text-[var(--ink-soft)]">{user.name}</span>
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] px-4 py-5 lg:px-6">{children}</main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} tenantSlug={tenant.slug} />
    </div>
  );
}
