import { ArrowRight, CalendarCheck, MessageSquare, Sparkles, TrendingUp } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { LoginForm } from "@/components/login-form";
import { getSession } from "@/lib/auth";

export const metadata = { title: "로그인" };

export default async function LoginPage() {
  const session = await getSession();
  if (session) redirect("/app/dashboard");

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.02fr_1fr]">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-[#0B0F19] p-12 text-white lg:flex">
        <div className="absolute inset-0 opacity-[0.05]" style={{ backgroundImage: "radial-gradient(#fff 1px, transparent 1px)", backgroundSize: "24px 24px" }} />
        <Link href="/" className="relative flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white text-[#0B0F19]">
            <Sparkles size={16} strokeWidth={2.3} />
          </span>
          <span className="text-[16px] font-bold tracking-[-0.03em]">ReserveFlow AI</span>
        </Link>

        <div className="relative max-w-md">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-300">Store Operations OS</p>
          <h1 className="mt-4 text-[34px] font-bold leading-[1.22] tracking-[-0.04em]">
            예약 접수부터
            <br />
            재방문 케어까지,
            <br />
            한 화면에서.
          </h1>
          <p className="mt-4 text-[14px] leading-relaxed text-slate-400">
            24시간 AI 상담, 예약금 결제, 칸반 CRM, 노쇼 방지 알림. 예약으로 운영되는 모든 매장을 위한 올인원 플랫폼입니다.
          </p>

          <div className="mt-8 space-y-3">
            {[
              { icon: MessageSquare, title: "24/7 AI 고객응대", body: "매장 지식베이스로 즉시 응답, 상담원 연결까지" },
              { icon: CalendarCheck, title: "실시간 예약 · 잔여 시간", body: "담당자·룸 단위 스케줄 충돌 없이 배정" },
              { icon: TrendingUp, title: "노쇼 32% 감소", body: "D-1·2시간 전 리마인더 자동 발송" },
            ].map((item) => (
              <div key={item.title} className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/[0.03] p-3.5">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 text-white">
                  <item.icon size={15} />
                </span>
                <div>
                  <p className="text-[13px] font-semibold text-white">{item.title}</p>
                  <p className="mt-0.5 text-[12px] text-slate-400">{item.body}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative flex items-center gap-2 text-[11.5px] text-slate-500">
          <span>© 2026 ReserveFlow AI</span>
          <span>·</span>
          <span>서울 서초구 방배동</span>
        </div>
      </div>

      <div className="flex items-center justify-center px-5 py-10">
        <div className="w-full max-w-[380px]">
          <Link href="/" className="mb-8 flex items-center gap-2 lg:hidden">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--ink)] text-[var(--surface)]">
              <Sparkles size={14} />
            </span>
            <span className="text-[15px] font-bold tracking-[-0.03em]">ReserveFlow AI</span>
          </Link>

          <h2 className="text-[24px] font-bold tracking-[-0.03em] text-[var(--ink)]">매장 운영 콘솔 로그인</h2>
          <p className="mt-1.5 text-[13px] text-[var(--muted)]">예약·고객·매출 데이터를 한 곳에서 관리하세요.</p>

          <div className="mt-7">
            <LoginForm />
          </div>

          <div className="mt-6 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
            <p className="text-[11.5px] font-semibold text-[var(--ink)]">처음이신가요?</p>
            <p className="mt-1 text-[11.5px] leading-relaxed text-[var(--muted)]">
              카드 등록 없이 5분 만에 매장을 열고 예약 페이지를 받아보세요.
            </p>
            <Link href="/signup" className="mt-2.5 inline-flex items-center gap-1 text-[12px] font-semibold text-[var(--brand)] hover:underline">
              무료로 매장 만들기 <ArrowRight size={13} />
            </Link>
          </div>

          <p className="mt-6 text-center text-[11px] text-[var(--muted)]">
            <Link href="/" className="hover:text-[var(--ink)]">
              서비스 소개
            </Link>
            <span className="mx-2 text-[var(--line-strong)]">|</span>
            <Link href="/book/salon-muse" className="hover:text-[var(--ink)]">
              고객 예약 페이지 예시
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
