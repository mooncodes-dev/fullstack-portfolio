import { ArrowLeft, Sparkles } from "lucide-react";
import Link from "next/link";

import { LookupClient } from "@/components/booking/lookup-client";
import { db } from "@/lib/db";

export const metadata = { title: "예약 조회 · 변경" };

export default async function LookupPage({ searchParams }: { searchParams: Promise<{ tenant?: string; phone?: string }> }) {
  const query = await searchParams;
  const tenants = await db.tenant.findMany({ select: { slug: true, name: true }, orderBy: { createdAt: "asc" }, take: 50 });

  return (
    <div className="min-h-dvh bg-[var(--bg)]">
      <header className="border-b border-[var(--line)] bg-[var(--surface)]">
        <div className="mx-auto flex h-14 max-w-[600px] items-center justify-between px-4">
          <Link href="/" className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--ink)] text-[var(--surface)]">
              <Sparkles size={13} />
            </span>
            <span className="text-[13.5px] font-bold tracking-[-0.02em]">ReserveFlow AI</span>
          </Link>
          <Link href={query.tenant ? `/book/${query.tenant}` : "/"} className="inline-flex items-center gap-1 text-[11.5px] text-[var(--muted)] hover:text-[var(--ink)]">
            <ArrowLeft size={12} /> 예약 페이지
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-[600px] px-4 py-7">
        <h1 className="text-[21px] font-bold tracking-[-0.03em] text-[var(--ink)]">예약 조회 · 변경 · 취소</h1>
        <p className="mt-1 text-[12.5px] text-[var(--muted)]">연락처만 있으면 예약을 확인하고 셀프로 변경할 수 있습니다.</p>

        <div className="mt-5">
          <LookupClient tenants={tenants} defaultTenant={query.tenant ?? null} defaultPhone={query.phone ?? ""} />
        </div>
      </main>
    </div>
  );
}
