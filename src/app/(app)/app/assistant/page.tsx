import { Bot, CircleAlert, MessageSquare, Ticket, TrendingUp } from "lucide-react";
import Link from "next/link";

import { FaqManager } from "@/components/assistant/faq-manager";
import { ChatSimulator } from "@/components/assistant/chat-simulator";
import { ConversationExplorer } from "@/components/assistant/conversation-explorer";
import { TicketList } from "@/components/assistant/ticket-list";
import { Badge, ButtonLink, Card, CardHeader, Kpi, cn } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { formatPercent } from "@/lib/format";
import { addDaysKey, kstInstant, todayKey } from "@/lib/time";

export const metadata = { title: "AI 고객응대" };

export default async function AssistantPage({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string }>;
}) {
  const params = await searchParams;
  const ctx = await requireAuth();
  const tenantId = ctx.tenant.id;
  const tab = ["conversations", "tickets", "knowledge", "test"].includes(params.tab ?? "") ? (params.tab as string) : "conversations";

  const monthStart = kstInstant(addDaysKey(todayKey(), -30));

  const [conversations, tickets, faqs, questions, tenant, stats] = await Promise.all([
    db.conversation.findMany({
      where: { tenantId },
      include: {
        messages: { orderBy: { createdAt: "asc" } },
        tickets: { select: { id: true, status: true, topic: true } },
      },
      orderBy: { lastMessageAt: "desc" },
      take: 60,
    }),
    db.supportTicket.findMany({ where: { tenantId }, orderBy: [{ status: "asc" }, { createdAt: "desc" }], take: 40 }),
    db.faq.findMany({ where: { tenantId }, orderBy: { sortOrder: "asc" } }),
    db.bookingQuestion.findMany({ where: { tenantId }, orderBy: { sortOrder: "asc" } }),
    db.tenant.findUnique({ where: { id: tenantId }, select: { assistantName: true, assistantTone: true, slug: true, afterHoursMessage: true, name: true } }),
    Promise.all([
      db.conversation.count({ where: { tenantId, startedAt: { gte: monthStart } } }),
      db.conversation.count({ where: { tenantId, startedAt: { gte: monthStart }, status: "CLOSED" } }),
      db.conversation.count({ where: { tenantId, startedAt: { gte: monthStart }, status: "HANDOFF" } }),
      db.conversation.count({ where: { tenantId, startedAt: { gte: monthStart }, afterHours: true } }),
    ]),
  ]);

  const [total30, closed30, handoff30, afterHours30] = stats;
  const autoRate = total30 > 0 ? ((total30 - handoff30) / total30) * 100 : 0;

  const tabs = [
    { key: "conversations", label: "상담 로그", count: conversations.filter((row) => row.status === "HANDOFF").length },
    { key: "tickets", label: "상담원 티켓", count: tickets.filter((row) => row.status === "OPEN").length },
    { key: "knowledge", label: "지식베이스", count: faqs.length },
    { key: "test", label: "테스트 콘솔", count: null },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">AI 고객응대</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            {tenant?.name}의 24시간 상담 봇 <strong className="font-semibold text-[var(--ink-soft)]">{tenant?.assistantName}</strong> · 지식베이스 {faqs.length}건으로 응대합니다
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ButtonLink href={`/book/${ctx.tenant.slug}`} target="_blank" size="sm" variant="secondary">
            위젯에서 보기
          </ButtonLink>
          <ButtonLink href="/app/settings?tab=assistant" size="sm">
            응대 설정
          </ButtonLink>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi label="최근 30일 대화" value={`${total30}건`} hint={`영업시간 외 ${afterHours30}건 자동 응대`} icon={<MessageSquare size={14} />} tone="brand" />
        <Kpi label="AI 자동 해결률" value={formatPercent(autoRate, 0)} hint={`종료 ${closed30}건 · 상담원 연결 ${handoff30}건`} icon={<Bot size={14} />} />
        <Kpi label="상담원 연결 요청" value={`${tickets.filter((row) => row.status === "OPEN").length}건`} hint="미처리 티켓" icon={<Ticket size={14} />} />
        <Kpi label="지식베이스 커버리지" value={`${faqs.filter((faq) => faq.isActive).length}건`} hint={`예약 설문 ${questions.length}문항`} icon={<TrendingUp size={14} />} />
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {tabs.map((item) => (
          <Link key={item.key} href={`/app/assistant?tab=${item.key}`} className={cn("chip h-8", tab === item.key && "chip-active")}>
            {item.label}
            {item.count !== null ? <span className="text-[10px] opacity-70">{item.count}</span> : null}
          </Link>
        ))}
      </div>

      {tab === "conversations" ? (
        <ConversationExplorer
          conversations={conversations.map((conversation) => ({
            id: conversation.id,
            visitorName: conversation.visitorName,
            phone: conversation.phone,
            status: conversation.status,
            afterHours: conversation.afterHours,
            startedAt: conversation.startedAt.toISOString(),
            lastMessageAt: conversation.lastMessageAt.toISOString(),
            messages: conversation.messages.map((message) => ({
              id: message.id,
              role: message.role,
              content: message.content,
              intent: message.intent,
              createdAt: message.createdAt.toISOString(),
            })),
            tickets: conversation.tickets,
          }))}
          assistantName={tenant?.assistantName ?? "리저브"}
          tenantSlug={ctx.tenant.slug}
        />
      ) : null}

      {tab === "tickets" ? (
        <TicketList
          tickets={tickets.map((ticket) => ({
            id: ticket.id,
            name: ticket.name,
            phone: ticket.phone,
            topic: ticket.topic,
            message: ticket.message,
            status: ticket.status,
            priority: ticket.priority,
            createdAt: ticket.createdAt.toISOString(),
            conversationId: ticket.conversationId,
          }))}
        />
      ) : null}

      {tab === "knowledge" ? <FaqManager faqs={faqs.map((faq) => ({ id: faq.id, question: faq.question, answer: faq.answer, category: faq.category, keywords: faq.keywords, isActive: faq.isActive }))} questions={questions.map((question) => ({ id: question.id, label: question.label, type: question.type, required: question.required }))} /> : null}

      {tab === "test" ? <ChatSimulator tenantSlug={ctx.tenant.slug} assistantName={tenant?.assistantName ?? "리저브"} /> : null}

      {tab === "conversations" && conversations.length === 0 ? (
        <Card>
          <CardHeader title="아직 대화가 없습니다" description="예약 페이지의 AI 위젯에서 고객이 질문하면 이곳에 기록됩니다." />
          <div className="flex items-center gap-2 px-5 py-4 text-[12px] text-[var(--muted)]">
            <CircleAlert size={14} /> 테스트 콘솔에서 대화를 만들어 동작을 확인할 수 있습니다.
          </div>
        </Card>
      ) : null}

      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-[var(--muted)]">
          <Badge tone="brand">응대 방식</Badge>
          <span>매장 정보 · FAQ · 서비스 가격 · 영업시간을 근거로 답변합니다.</span>
          <span className="text-[var(--line-strong)]">|</span>
          <span>영업시간 외 자동 부재중 안내 후 상담원 티켓을 생성합니다.</span>
        </div>
      </Card>
    </div>
  );
}
