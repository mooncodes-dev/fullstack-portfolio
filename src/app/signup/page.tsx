import { ArrowLeft, Sparkles } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";

import { SignupForm } from "@/components/signup-form";
import { getSession } from "@/lib/auth";

export const metadata = { title: "매장 만들기" };

export default async function SignupPage() {
  const session = await getSession();
  if (session) redirect("/app/dashboard");

  return (
    <div className="min-h-dvh bg-[var(--bg)]">
      <header className="border-b border-[var(--line)] bg-[var(--surface)]">
        <div className="mx-auto flex h-14 max-w-[1080px] items-center justify-between px-5">
          <Link href="/" className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--ink)] text-[var(--surface)]">
              <Sparkles size={14} />
            </span>
            <span className="text-[15px] font-bold tracking-[-0.03em]">ReserveFlow AI</span>
          </Link>
          <Link href="/login" className="inline-flex items-center gap-1 text-[12.5px] text-[var(--muted)] hover:text-[var(--ink)]">
            <ArrowLeft size={13} /> 로그인
          </Link>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1080px] gap-10 px-5 py-10 lg:grid-cols-[1fr_1.05fr] lg:gap-14 lg:py-16">
        <div className="lg:pt-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--brand)]">14일 무료 체험</p>
          <h1 className="mt-3 text-[30px] font-bold leading-[1.25] tracking-[-0.04em] text-[var(--ink)] lg:text-[34px]">
            매장을 열면, 예약 페이지가
            <br />
            바로 생깁니다.
          </h1>
          <p className="mt-3 max-w-md text-[13.5px] leading-relaxed text-[var(--muted)]">
            업종을 선택하면 서비스 메뉴, 영업시간, 예약금 정책, 자주 묻는 질문이 자동으로 세팅됩니다. 5분이면 고객이 예약할 수 있는
            상태가 됩니다.
          </p>

          <ul className="mt-7 space-y-3">
            {[
              "업종별 서비스·가격 프리셋 자동 생성",
              "24시간 AI 상담 봇 · 지식베이스 포함",
              "예약금 결제·영수증·취소 정책까지 기본 제공",
              "임베드 위젯으로 기존 홈페이지·블로그에 1줄 연결",
            ].map((item) => (
              <li key={item} className="flex items-start gap-2.5 text-[13px] text-[var(--ink-soft)]">
                <span className="mt-1 flex h-4 w-4 items-center justify-center rounded-full bg-[var(--brand-soft)] text-[9px] font-bold text-[var(--brand-ink)]">
                  ✓
                </span>
                {item}
              </li>
            ))}
          </ul>

          <div className="mt-8 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
            <p className="text-[11.5px] font-medium text-[var(--muted)]">데모 매장에서 먼저 둘러보기</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Link href="/book/salon-muse" className="chip">살롱 뮤즈 (뷰티)</Link>
              <Link href="/book/barun-dental" className="chip">바른치과 (의료)</Link>
              <Link href="/book/grace-academy" className="chip">그레이스 학원 (교육)</Link>
            </div>
          </div>
        </div>

        <div className="card p-5 lg:p-6">
          <SignupForm />
        </div>
      </div>
    </div>
  );
}
