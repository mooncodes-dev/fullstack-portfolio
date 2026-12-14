import {
  ArrowRight,
  ArrowUpRight,
  BellRing,
  Bot,
  CalendarCheck,
  CalendarDays,
  Check,
  Columns3,
  CreditCard,
  MessageSquare,
  Scissors,
  ShieldCheck,
  Sparkles,
  Star,
  TrendingUp,
  Users,
  Zap,
} from "lucide-react";
import Link from "next/link";

import { ThemeToggle } from "@/components/theme-toggle";

export const metadata = { title: "ReserveFlow AI — 예약·상담·CRM 올인원" };

const FEATURES = [
  {
    icon: MessageSquare,
    title: "24/7 AI 고객응대",
    body: "매장 FAQ·가격·영업시간 지식베이스로 즉시 답변하고, 답이 없으면 상담원 티켓을 만듭니다.",
    tag: "영업시간 외 자동 응대",
  },
  {
    icon: CalendarCheck,
    title: "실시간 예약 포털",
    body: "담당자·시술별 잔여 시간을 실시간 계산. 예약금 결제와 확정 알림톡까지 한 번에.",
    tag: "임베드 위젯 1줄",
  },
  {
    icon: Columns3,
    title: "칸반 CRM 파이프라인",
    body: "신규 문의 → 예약 확정 → 방문 완료 → 재방문 케어. 드래그만으로 리드가 움직입니다.",
    tag: "고객 360 프로필",
  },
  {
    icon: CalendarDays,
    title: "스마트 타임테이블",
    body: "담당자 컬럼별 일간·주간·월간 뷰. 예약을 끌어 옮기면 시간 변경과 알림이 자동 처리됩니다.",
    tag: "노쇼·취소 관리",
  },
  {
    icon: BellRing,
    title: "노쇼 방지 리마인더",
    body: "D-1 안내와 2시간 전 리마인더를 알림톡으로 자동 발송. 템플릿은 매장 말투로 수정.",
    tag: "노쇼율 −32%",
  },
  {
    icon: TrendingUp,
    title: "매출 · 운영 분석",
    body: "객단가, 인기 서비스, 담당자 기여도, 시간대 분포까지. 다음 주 인력 배치를 데이터로 정합니다.",
    tag: "일/주/월 리포트",
  },
];

const STORES = [
  { name: "살롱 뮤즈", type: "뷰티 · 헤어", slug: "salon-muse" },
  { name: "바른치과", type: "의료 · 치과", slug: "barun-dental" },
  { name: "그레이스 학원", type: "교육 · 교습소", slug: "grace-academy" },
];

const PLANS = [
  {
    name: "스타터",
    price: "39,000",
    description: "1인 매장 · 예약과 고객관리 시작",
    features: ["담당자 2명", "예약 포털 · 위젯", "AI 상담 월 300건", "알림톡 월 500건", "기본 리포트"],
    highlight: false,
  },
  {
    name: "프로",
    price: "89,000",
    description: "성장하는 매장 · CRM과 분석까지",
    features: ["담당자 무제한", "칸반 CRM · 고객 360", "AI 상담 무제한", "알림톡 월 3,000건", "매출 분석 · CSV 내보내기", "멀티 매장 1개"],
    highlight: true,
  },
  {
    name: "엔터프라이즈",
    price: "문의",
    description: "다지점 · 프랜차이즈",
    features: ["매장 무제한", "본사 통합 대시보드", "전용 도메인 · 화이트라벨", "SSO · 감사 로그", "전담 온보딩"],
    highlight: false,
  },
];

const FAQS = [
  {
    q: "예약금 결제 수수료가 있나요?",
    a: "없습니다. 예약금은 고객 카드로 결제되고 전액 매장 정산으로 잡힙니다. PG 수수료만 별도입니다.",
  },
  {
    q: "기존 홈페이지나 네이버 블로그에 붙일 수 있나요?",
    a: "네. 설정 > 위젯에서 iframe 코드 한 줄을 복사해 HTML 모드에 붙이면 예약 위젯이 그대로 동작합니다.",
  },
  {
    q: "AI 상담은 어떤 근거로 답하나요?",
    a: "매장이 등록한 FAQ, 서비스 가격, 영업시간, 주차·오시는 길, 예약 정책만 근거로 답합니다. 모르는 질문은 상담원 연결로 넘깁니다.",
  },
  {
    q: "직원별로 권한을 나눌 수 있나요?",
    a: "대표 · 매니저 · 담당자 3단계 권한을 제공합니다. 담당자는 배정된 예약과 고객 응대만 볼 수 있습니다.",
  },
  {
    q: "데이터를 다른 곳으로 옮길 수 있나요?",
    a: "예약·고객·매출 데이터를 CSV로 언제든 내려받을 수 있습니다. PostgreSQL로 전환해 직접 운영하는 것도 가능합니다.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-dvh bg-[var(--surface)]">
      <header className="sticky top-0 z-40 border-b border-[var(--line)] bg-[color-mix(in_srgb,var(--surface)_86%,transparent)] backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1120px] items-center justify-between px-5">
          <Link href="/" className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--ink)] text-[var(--surface)]">
              <Sparkles size={16} strokeWidth={2.2} />
            </span>
            <span className="text-[16px] font-bold tracking-[-0.03em] text-[var(--ink)]">ReserveFlow</span>
            <span className="rounded border border-[var(--line)] px-1 py-0.5 text-[9px] font-semibold text-[var(--muted)]">AI</span>
          </Link>
          <nav className="hidden items-center gap-6 text-[13px] text-[var(--ink-soft)] md:flex">
            <a href="#features" className="hover:text-[var(--ink)]">기능</a>
            <a href="#ai" className="hover:text-[var(--ink)]">AI 상담</a>
            <a href="#pricing" className="hover:text-[var(--ink)]">요금제</a>
            <a href="#faq" className="hover:text-[var(--ink)]">FAQ</a>
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link href="/login" className="hidden h-9 items-center rounded-lg px-3 text-[13px] font-medium text-[var(--ink-soft)] hover:bg-[var(--surface-2)] sm:inline-flex">
              로그인
            </Link>
            <Link href="/signup" className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[var(--ink)] px-3.5 text-[13px] font-semibold text-[var(--surface)] hover:bg-[var(--ink-soft)]">
              무료로 시작 <ArrowRight size={13} />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-[var(--line)] bg-[var(--surface)]">
        <div className="absolute inset-0 bg-[radial-gradient(60%_50%_at_50%_0%,color-mix(in_srgb,var(--brand)_7%,transparent),transparent)]" />
        <div className="relative mx-auto grid max-w-[1120px] items-center gap-10 px-5 py-14 lg:grid-cols-[1fr_1.05fr] lg:py-20">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--line)] bg-[var(--surface)] px-3 py-1 text-[11.5px] font-medium text-[var(--ink-soft)]">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              예약 · 상담 · CRM 올인원 B2B SaaS
            </span>
            <h1 className="mt-5 text-[38px] font-bold leading-[1.16] tracking-[-0.045em] text-[var(--ink)] sm:text-[46px]">
              예약 접수부터
              <br />
              재방문 케어까지,
              <br />
              <span className="text-[var(--brand)]">한 화면에서.</span>
            </h1>
            <p className="mt-5 max-w-md text-[14px] leading-relaxed text-[var(--muted)]">
              24시간 AI 상담, 실시간 예약 포털, 예약금 결제, 칸반 CRM, 노쇼 방지 알림까지.
              <br className="hidden sm:block" />
              뷰티·병의원·학원·피트니스 매장을 위한 운영 OS입니다.
            </p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link href="/signup" className="inline-flex h-11 items-center gap-2 rounded-xl bg-[var(--ink)] px-5 text-[14px] font-semibold text-[var(--surface)] hover:bg-[var(--ink-soft)]">
                무료로 매장 만들기 <ArrowRight size={15} />
              </Link>
              <Link href="/book/salon-muse" className="inline-flex h-11 items-center gap-2 rounded-xl border border-[var(--line-strong)] bg-[var(--surface)] px-5 text-[14px] font-semibold text-[var(--ink)] hover:bg-[var(--surface-2)]">
                고객 예약 화면 보기 <ArrowUpRight size={14} />
              </Link>
            </div>
            <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11.5px] text-[var(--muted)]">
              <span className="inline-flex items-center gap-1"><Check size={12} className="text-emerald-600" /> 카드 등록 없이 14일</span>
              <span className="inline-flex items-center gap-1"><Check size={12} className="text-emerald-600" /> 5분 만에 매장 오픈</span>
              <span className="inline-flex items-center gap-1"><Check size={12} className="text-emerald-600" /> 예약금 수수료 0%</span>
            </div>
          </div>

          {/* Product mock */}
          <div className="relative">
            <div className="absolute -inset-3 rounded-[26px] bg-[var(--brand)]/5" />
            <div className="relative overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] shadow-[0_20px_60px_-30px_rgba(16,24,40,0.35)]">
              <div className="flex items-center gap-1.5 border-b border-[var(--line)] bg-[var(--surface-2)] px-3 py-2">
                <span className="h-2 w-2 rounded-full bg-rose-400/70" />
                <span className="h-2 w-2 rounded-full bg-amber-400/70" />
                <span className="h-2 w-2 rounded-full bg-emerald-400/70" />
                <span className="ml-2 rounded bg-[var(--surface)] px-2 py-0.5 text-[9px] text-[var(--muted)]">app.reserveflow.ai/app/dashboard</span>
              </div>
              <div className="flex">
                <div className="hidden w-28 shrink-0 border-r border-[var(--line)] bg-[var(--surface-2)] p-2 sm:block">
                  <div className="mb-2 flex items-center gap-1">
                    <span className="flex h-4 w-4 items-center justify-center rounded bg-[var(--ink)] text-[var(--surface)]"><Sparkles size={8} /></span>
                    <span className="text-[8px] font-bold text-[var(--ink)]">ReserveFlow</span>
                  </div>
                  {["대시보드", "캘린더", "예약 관리", "고객", "CRM", "AI 상담", "분석"].map((item, index) => (
                    <div key={item} className={`mb-0.5 rounded px-1.5 py-1 text-[8px] ${index === 0 ? "bg-[var(--surface)] font-semibold text-[var(--ink)] shadow-sm" : "text-[var(--muted)]"}`}>
                      {item}
                    </div>
                  ))}
                </div>
                <div className="flex-1 p-2.5">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-[8px] text-[var(--muted)]">2026년 12월 14일 일요일</p>
                      <p className="text-[11px] font-bold text-[var(--ink)]">좋은 아침이에요, 회문 님</p>
                    </div>
                    <span className="rounded bg-[var(--ink)] px-1.5 py-0.5 text-[7px] font-semibold text-[var(--surface)]">예약 페이지</span>
                  </div>
                  <div className="mt-2 grid grid-cols-4 gap-1.5">
                    {[
                      { label: "오늘 예약", value: "12건" },
                      { label: "오늘 매출", value: "648,000" },
                      { label: "신규 문의", value: "5건" },
                      { label: "AI 상담", value: "18건" },
                    ].map((kpi) => (
                      <div key={kpi.label} className="rounded-md border border-[var(--line)] bg-[var(--surface)] p-1.5">
                        <p className="text-[6.5px] text-[var(--muted)]">{kpi.label}</p>
                        <p className="text-[9.5px] font-bold tabular-nums text-[var(--ink)]">{kpi.value}</p>
                      </div>
                    ))}
                  </div>
                  <div className="mt-2 rounded-md border border-[var(--line)] bg-[var(--surface)] p-2">
                    <div className="flex items-center justify-between">
                      <p className="text-[8px] font-semibold text-[var(--ink)]">오늘의 예약</p>
                      <span className="text-[7px] text-[var(--brand)]">캘린더 →</span>
                    </div>
                    {[
                      { time: "10:00", name: "김서연", service: "프리미엄 컷 · 지은", color: "#4F46E5" },
                      { time: "11:30", name: "이도윤", service: "클리닉 · 하늘", color: "#0EA5E9" },
                      { time: "13:00", name: "박지민", service: "염색 · 지은", color: "#4F46E5" },
                      { time: "15:00", name: "최유진", service: "펌 · 하늘", color: "#0EA5E9" },
                    ].map((row) => (
                      <div key={row.time} className="mt-1 flex items-center gap-1.5">
                        <span className="w-6 text-[7px] tabular-nums text-[var(--muted)]">{row.time}</span>
                        <span className="h-3 w-0.5 rounded-full" style={{ background: row.color }} />
                        <span className="text-[7.5px] font-medium text-[var(--ink)]">{row.name}</span>
                        <span className="truncate text-[7px] text-[var(--muted)]">{row.service}</span>
                        <span className="ml-auto rounded bg-emerald-50 px-1 text-[6px] text-emerald-700">확정</span>
                      </div>
                    ))}
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-1.5">
                    <div className="rounded-md border border-[var(--line)] bg-[var(--surface)] p-2">
                      <p className="text-[7px] text-[var(--muted)]">매출 추이</p>
                      <svg viewBox="0 0 100 26" className="mt-1 w-full">
                        <path d="M0 20 L14 16 L28 18 L42 11 L56 13 L70 7 L84 9 L100 3" fill="none" stroke="#4F46E5" strokeWidth="1.6" strokeLinecap="round" />
                        <path d="M0 20 L14 16 L28 18 L42 11 L56 13 L70 7 L84 9 L100 3 L100 26 L0 26 Z" fill="#4F46E5" opacity="0.08" />
                      </svg>
                    </div>
                    <div className="rounded-md border border-[var(--line)] bg-[var(--surface)] p-2">
                      <p className="text-[7px] text-[var(--muted)]">CRM 파이프라인</p>
                      <div className="mt-1 space-y-1">
                        {[
                          { label: "신규", width: "70%", color: "#4F46E5" },
                          { label: "확정", width: "45%", color: "#0EA5E9" },
                          { label: "케어", width: "30%", color: "#F59E0B" },
                        ].map((bar) => (
                          <div key={bar.label} className="flex items-center gap-1">
                            <span className="w-3 text-[6px] text-[var(--muted)]">{bar.label}</span>
                            <span className="h-1 rounded-full" style={{ width: bar.width, background: bar.color }} />
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Floating AI chat */}
            <div className="absolute -bottom-6 -left-2 hidden w-[210px] rounded-xl border border-[var(--line)] bg-[var(--surface)] p-2.5 shadow-xl shadow-black/10 sm:block">
              <div className="flex items-center gap-1.5">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[var(--brand)] text-white"><Bot size={10} /></span>
                <p className="text-[8px] font-semibold text-[var(--ink)]">리저브 · AI 상담</p>
                <span className="ml-auto text-[6px] text-emerald-600">온라인</span>
              </div>
              <div className="mt-1.5 space-y-1">
                <p className="ml-auto w-fit rounded-md bg-[var(--ink)] px-1.5 py-1 text-[7px] text-[var(--surface)]">내일 3시 예약 가능해요?</p>
                <p className="w-fit rounded-md bg-[var(--surface-2)] px-1.5 py-1 text-[7px] text-[var(--ink-soft)]">내일 15:00, 16:30 가능합니다. 예약 페이지에서 바로 확정할 수 있어요.</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Store strip */}
      <section className="border-b border-[var(--line)] bg-[var(--surface-2)]">
        <div className="mx-auto flex max-w-[1120px] flex-wrap items-center justify-between gap-4 px-5 py-5">
          <p className="text-[11.5px] font-medium text-[var(--muted)]">예약으로 운영되는 매장이 ReserveFlow를 씁니다</p>
          <div className="flex flex-wrap items-center gap-2">
            {STORES.map((store) => (
              <Link key={store.slug} href={`/book/${store.slug}`} className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1.5 text-[11.5px] text-[var(--ink-soft)] hover:border-[var(--line-strong)]">
                <span className="flex h-4 w-4 items-center justify-center rounded bg-[var(--brand-soft)] text-[8px] font-bold text-[var(--brand-ink)]">{store.name.slice(0, 1)}</span>
                <span className="font-medium">{store.name}</span>
                <span className="text-[10px] text-[var(--muted)]">{store.type}</span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-[1120px] px-5 py-16">
        <div className="max-w-xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--brand)]">All-in-one</p>
          <h2 className="mt-2 text-[28px] font-bold leading-tight tracking-[-0.04em] text-[var(--ink)]">예약 앱, 상담 채널, CRM, 매출 장부를 하나로</h2>
          <p className="mt-3 text-[13.5px] leading-relaxed text-[var(--muted)]">
            예약을 받는 순간부터 방문·결제·재방문까지 데이터가 이어집니다. 엑셀과 메신저로 흩어져 있던 운영을 한 곳에 모았습니다.
          </p>
        </div>

        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feature) => (
            <div key={feature.title} className="card card-hover p-5">
              <div className="flex items-center justify-between">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--brand-soft)] text-[var(--brand-ink)]">
                  <feature.icon size={17} strokeWidth={1.9} />
                </span>
                <span className="rounded-full border border-[var(--line)] px-2 py-0.5 text-[10px] font-medium text-[var(--muted)]">{feature.tag}</span>
              </div>
              <h3 className="mt-3.5 text-[15px] font-bold tracking-[-0.02em] text-[var(--ink)]">{feature.title}</h3>
              <p className="mt-1.5 text-[12.5px] leading-relaxed text-[var(--muted)]">{feature.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Product gallery */}
      <section className="border-y border-[var(--line)] bg-[var(--surface-2)]">
        <div className="mx-auto max-w-[1120px] px-5 py-14">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--brand)]">Product</p>
              <h2 className="mt-2 text-[26px] font-bold tracking-[-0.04em] text-[var(--ink)]">실제로 이렇게 동작합니다</h2>
            </div>
            <Link href="/book/salon-muse" className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] bg-[var(--surface)] px-3.5 text-[12.5px] font-semibold text-[var(--ink)]">
              라이브 데모 열기 <ArrowUpRight size={12} />
            </Link>
          </div>
          <div className="mt-6 grid gap-3 lg:grid-cols-3">
            {[
              { src: "/screenshots/dashboard.png", title: "운영 대시보드", body: "오늘 예약·매출·AI 상담·파이프라인을 한눈에" },
              { src: "/screenshots/portal.png", title: "고객 예약 페이지", body: "5단계 예약 · 실시간 잔여 시간 · 예약금 결제" },
              { src: "/screenshots/crm.png", title: "칸반 CRM", body: "리드 단계 이동과 고객 360 프로필" },
            ].map((shot) => (
              <figure key={shot.src} className="overflow-hidden rounded-xl border border-[var(--line)] bg-[var(--surface)]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={shot.src} alt={shot.title} className="aspect-[16/10] w-full object-cover object-top" loading="lazy" />
                <figcaption className="border-t border-[var(--line)] px-3.5 py-2.5">
                  <p className="text-[12.5px] font-semibold text-[var(--ink)]">{shot.title}</p>
                  <p className="text-[11px] text-[var(--muted)]">{shot.body}</p>
                </figcaption>
              </figure>
            ))}
          </div>
        </div>
      </section>

      {/* AI section */}
      <section id="ai" className="border-y border-[var(--line)] bg-[var(--surface-2)]">
        <div className="mx-auto grid max-w-[1120px] items-center gap-10 px-5 py-16 lg:grid-cols-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--brand)]">AI Customer Care</p>
            <h2 className="mt-2 text-[28px] font-bold leading-tight tracking-[-0.04em] text-[var(--ink)]">
              밤 11시 문의도
              <br />
              다음 날 아침에 답이 와 있지 않습니다.
            </h2>
            <p className="mt-3 text-[13.5px] leading-relaxed text-[var(--muted)]">
              매장이 등록한 FAQ·가격·주차·시술 전후 안내를 학습한 AI가 즉시 답합니다. 예약 의사가 보이면 예약 페이지로 자연스럽게 연결하고, 해결이
              어려운 문의는 상담원 티켓으로 남깁니다.
            </p>
            <div className="mt-5 space-y-2.5">
              {[
                { icon: Zap, title: "평균 응답 1.2초", body: "지식베이斯 매칭 → 즉시 답변" },
                { icon: CalendarCheck, title: "예약 전환 연결", body: "대화 중 잔여 시간 조회와 예약 버튼" },
                { icon: ShieldCheck, title: "근거 없는 답변 금지", body: "매장 정보에 없으면 상담원 연결" },
              ].map((item) => (
                <div key={item.title} className="flex items-start gap-2.5">
                  <span className="mt-0.5 flex h-6 w-6 items-center justify-center rounded-md bg-[var(--surface)] text-[var(--brand)]">
                    <item.icon size={12} />
                  </span>
                  <div>
                    <p className="text-[12.5px] font-semibold text-[var(--ink)]">{item.title}</p>
                    <p className="text-[11.5px] text-[var(--muted)]">{item.body}</p>
                  </div>
                </div>
              ))}
            </div>
            <Link href="/book/salon-muse" className="mt-6 inline-flex h-10 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] bg-[var(--surface)] px-4 text-[13px] font-semibold text-[var(--ink)]">
              실제 상담 위젯 체험 <ArrowUpRight size={13} />
            </Link>
          </div>

          <div className="relative">
            <div className="mx-auto w-full max-w-[360px] overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] shadow-xl shadow-black/10">
              <div className="flex items-center gap-2 bg-[var(--brand)] px-3.5 py-3 text-white">
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-white/20"><Bot size={14} /></span>
                <div>
                  <p className="text-[11.5px] font-semibold">리저브</p>
                  <p className="text-[9.5px] text-white/75">살롱 뮤즈 · 24시간 상담</p>
                </div>
              </div>
              <div className="space-y-2.5 bg-[var(--surface-2)] p-3">
                <div className="flex justify-end"><p className="rounded-xl rounded-br-sm bg-[var(--ink)] px-2.5 py-1.5 text-[11px] text-[var(--surface)]">주차 되나요?</p></div>
                <div className="flex items-end gap-1.5">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[var(--brand)] text-white"><Bot size={9} /></span>
                  <p className="rounded-xl rounded-bl-sm border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1.5 text-[11px] leading-relaxed text-[var(--ink)]">건물 지하 주차장 2시간 무료입니다. 데스크에서 주차 등록을 도와드려요.</p>
                </div>
                <div className="flex justify-end"><p className="rounded-xl rounded-br-sm bg-[var(--ink)] px-2.5 py-1.5 text-[11px] text-[var(--surface)]">금요일 저녁 7시 되나요?</p></div>
                <div className="flex items-end gap-1.5">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[var(--brand)] text-white"><Bot size={9} /></span>
                  <div className="rounded-xl rounded-bl-sm border border-[var(--line)] bg-[var(--surface)] px-2.5 py-1.5">
                    <p className="text-[11px] leading-relaxed text-[var(--ink)]">금요일 19:00, 19:30 가능합니다. 예약금 1만원 결제 후 확정됩니다.</p>
                    <span className="mt-1.5 inline-flex items-center gap-1 rounded bg-[var(--brand)] px-1.5 py-1 text-[9px] font-semibold text-white"><CalendarCheck size={8} /> 예약 페이지 열기</span>
                  </div>
                </div>
                <p className="pl-6 text-[9px] text-[var(--muted)]">지금은 영업시간 외입니다 · 예약은 24시간 접수</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Steps */}
      <section className="mx-auto max-w-[1120px] px-5 py-16">
        <div className="grid gap-6 lg:grid-cols-[1fr_1.1fr] lg:items-center">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--brand)]">How it works</p>
            <h2 className="mt-2 text-[28px] font-bold leading-tight tracking-[-0.04em] text-[var(--ink)]">오늘 매장을 열고, 내일 예약을 받습니다</h2>
            <p className="mt-3 text-[13.5px] leading-relaxed text-[var(--muted)]">업종만 고르면 서비스 메뉴, 영업시간, 예약금 정책, FAQ가 자동으로 세팅됩니다.</p>
            <Link href="/signup" className="mt-5 inline-flex h-10 items-center gap-1.5 rounded-lg bg-[var(--ink)] px-4 text-[13px] font-semibold text-[var(--surface)]">
              무료로 시작하기 <ArrowRight size={13} />
            </Link>
          </div>
          <div className="space-y-2.5">
            {[
              { step: "01", title: "업종 선택 · 매장 생성", body: "업종별 프리셋으로 5분 만에 예약 페이지 주소가 발급됩니다.", icon: Scissors },
              { step: "02", title: "서비스 · 담당자 · 근무표 설정", body: "시술 시간과 근무 시간을 넣으면 잔여 시간이 자동으로 계산됩니다.", icon: CalendarDays },
              { step: "03", title: "위젯을 홈페이지·블로그에 붙이기", body: "iframe 한 줄로 예약 버튼을 설치하고 AI 상담까지 함께 연결됩니다.", icon: CreditCard },
            ].map((item) => (
              <div key={item.step} className="card flex items-start gap-3 p-4">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--surface-2)] text-[var(--muted)]"><item.icon size={15} /></span>
                <div>
                  <p className="text-[10.5px] font-semibold text-[var(--brand)]">STEP {item.step}</p>
                  <p className="text-[13.5px] font-semibold text-[var(--ink)]">{item.title}</p>
                  <p className="mt-0.5 text-[12px] leading-relaxed text-[var(--muted)]">{item.body}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Metrics */}
      <section className="border-y border-[var(--line)] bg-[var(--ink)] text-white">
        <div className="mx-auto grid max-w-[1120px] gap-6 px-5 py-10 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { value: "−32%", label: "노쇼율 감소", sub: "리마인더 도입 3개월" },
            { value: "24/7", label: "상담 응대", sub: "영업시간 외 문의 자동 처리" },
            { value: "+18%", label: "재방문율", sub: "케어 파이프라인 운영 매장" },
            { value: "1.2초", label: "평균 응답", sub: "지식베이스 기반 답변" },
          ].map((metric) => (
            <div key={metric.label}>
              <p className="text-[30px] font-bold tracking-[-0.03em]">{metric.value}</p>
              <p className="mt-0.5 text-[12.5px] font-medium text-white/85">{metric.label}</p>
              <p className="text-[11px] text-white/50">{metric.sub}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="mx-auto max-w-[1120px] px-5 py-16">
        <div className="text-center">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--brand)]">Pricing</p>
          <h2 className="mt-2 text-[28px] font-bold tracking-[-0.04em] text-[var(--ink)]">매장 규모에 맞게, 숨은 수수료 없이</h2>
          <p className="mt-2 text-[13px] text-[var(--muted)]">모든 플랜 14일 무료 · 예약금 수수료 0% · 언제든 해지</p>
        </div>
        <div className="mt-8 grid gap-3 lg:grid-cols-3">
          {PLANS.map((plan) => (
            <div key={plan.name} className={`card relative p-5 ${plan.highlight ? "border-[var(--ink)] ring-1 ring-[var(--ink)]" : ""}`}>
              {plan.highlight ? <span className="absolute -top-2.5 left-5 rounded-full bg-[var(--ink)] px-2.5 py-0.5 text-[10px] font-semibold text-[var(--surface)]">가장 많이 선택</span> : null}
              <p className="text-[13px] font-semibold text-[var(--ink)]">{plan.name}</p>
              <p className="mt-1 text-[11.5px] text-[var(--muted)]">{plan.description}</p>
              <p className="mt-4 text-[26px] font-bold tracking-[-0.03em] text-[var(--ink)]">
                {plan.price === "문의" ? "문의" : `₩${plan.price}`}
                {plan.price !== "문의" ? <span className="text-[12px] font-medium text-[var(--muted)]"> /월</span> : null}
              </p>
              <ul className="mt-4 space-y-1.5">
                {plan.features.map((feature) => (
                  <li key={feature} className="flex items-start gap-1.5 text-[12px] text-[var(--ink-soft)]">
                    <Check size={12} className="mt-0.5 shrink-0 text-emerald-600" /> {feature}
                  </li>
                ))}
              </ul>
              <Link
                href={plan.name === "엔터프라이즈" ? "mailto:sales@reserveflow.ai" : "/signup"}
                className={`mt-5 inline-flex h-9 w-full items-center justify-center rounded-lg text-[12.5px] font-semibold ${plan.highlight ? "bg-[var(--ink)] text-[var(--surface)]" : "border border-[var(--line-strong)] text-[var(--ink)]"}`}
              >
                {plan.name === "엔터프라이즈" ? "도입 문의" : "무료로 시작"}
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* Testimonial */}
      <section className="border-y border-[var(--line)] bg-[var(--surface-2)]">
        <div className="mx-auto max-w-[840px] px-5 py-12 text-center">
          <div className="flex justify-center gap-0.5 text-amber-500">
            {Array.from({ length: 5 }).map((_, index) => (
              <Star key={index} size={14} fill="currentColor" />
            ))}
          </div>
          <p className="mt-4 text-[17px] font-medium leading-relaxed tracking-[-0.02em] text-[var(--ink)]">
            &ldquo;예약 전화 받느라 시술을 놓치는 일이 없어졌어요. 밤에 들어온 문의에 AI가 답을 남겨두고, 아침에 확정만 누르면 됩니다.&rdquo;
          </p>
          <p className="mt-3 text-[12px] text-[var(--muted)]">살롱 뮤즈 원장 · 방배점 (디자이너 4명 · 월 예약 480건)</p>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="mx-auto max-w-[840px] px-5 py-16">
        <h2 className="text-[24px] font-bold tracking-[-0.03em] text-[var(--ink)]">자주 묻는 질문</h2>
        <div className="mt-4 divide-y divide-[var(--line)] border-y border-[var(--line)]">
          {FAQS.map((faq) => (
            <details key={faq.q} className="group py-3.5">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-[13.5px] font-medium text-[var(--ink)]">
                {faq.q}
                <span className="text-[var(--muted)] transition-transform group-open:rotate-45">+</span>
              </summary>
              <p className="mt-2 text-[12.5px] leading-relaxed text-[var(--muted)]">{faq.a}</p>
            </details>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="border-t border-[var(--line)] bg-[var(--surface-2)]">
        <div className="mx-auto flex max-w-[1120px] flex-col items-start justify-between gap-5 px-5 py-12 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-[24px] font-bold tracking-[-0.03em] text-[var(--ink)]">지금 매장을 열고 첫 예약을 받아보세요</h2>
            <p className="mt-1.5 text-[13px] text-[var(--muted)]">카드 등록 없이 14일 · 데모 계정으로 먼저 둘러볼 수 있습니다.</p>
          </div>
          <div className="flex gap-2">
            <Link href="/signup" className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-[var(--ink)] px-4 text-[13px] font-semibold text-[var(--surface)]">
              무료로 시작 <ArrowRight size={13} />
            </Link>
            <Link href="/login" className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-[var(--line-strong)] bg-[var(--surface)] px-4 text-[13px] font-semibold text-[var(--ink)]">
              <Users size={13} /> 데모 로그인
            </Link>
          </div>
        </div>
      </section>

      <footer className="bg-[var(--surface)]">
        <div className="mx-auto max-w-[1120px] px-5 py-8">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <div className="flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--ink)] text-[var(--surface)]"><Sparkles size={13} /></span>
                <span className="text-[14px] font-bold tracking-[-0.02em] text-[var(--ink)]">ReserveFlow AI</span>
              </div>
              <p className="mt-2 max-w-xs text-[11.5px] leading-relaxed text-[var(--muted)]">
                예약 기반 매장을 위한 올인원 운영 플랫폼.
                <br />
                서울 서초구 방배동 · support@reserveflow.ai
              </p>
            </div>
            <div className="grid grid-cols-2 gap-x-10 gap-y-1.5 text-[11.5px] text-[var(--muted)] sm:grid-cols-3">
              <Link href="/login" className="hover:text-[var(--ink)]">매장 로그인</Link>
              <Link href="/signup" className="hover:text-[var(--ink)]">무료 시작</Link>
              <Link href="/book/salon-muse" className="hover:text-[var(--ink)]">예약 페이지</Link>
              <Link href="/book/lookup" className="hover:text-[var(--ink)]">예약 조회</Link>
              <a href="#features" className="hover:text-[var(--ink)]">기능</a>
              <a href="#pricing" className="hover:text-[var(--ink)]">요금제</a>
            </div>
          </div>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] pt-4 text-[10.5px] text-[var(--muted)]">
            <p>© 2026 ReserveFlow AI. All rights reserved.</p>
            <p className="inline-flex items-center gap-1"><ShieldCheck size={11} /> 개인정보는 예약 목적에만 사용됩니다.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
