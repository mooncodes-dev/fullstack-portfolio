"use client";

import { ArrowUpRight, BellOff, Bot, Check, MessageSquare, Phone, RefreshCcw, User } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { setConversationStatusAction } from "@/app/actions/support";
import { Badge, Button, EmptyState, cn } from "@/components/ui";
import { formatTime, formatDateKo } from "@/lib/time";

type Message = { id: string; role: string; content: string; intent: string | null; createdAt: string };
type Conversation = {
  id: string;
  visitorName: string | null;
  phone: string | null;
  status: string;
  afterHours: boolean;
  startedAt: string;
  lastMessageAt: string;
  messages: Message[];
  tickets: { id: string; status: string; topic: string }[];
};

export function ConversationExplorer({ conversations, assistantName, tenantSlug }: { conversations: Conversation[]; assistantName: string; tenantSlug: string }) {
  const router = useRouter();
  const [selectedId, setSelectedId] = useState(conversations[0]?.id ?? null);
  const [filter, setFilter] = useState<"all" | "HANDOFF" | "CLOSED">("all");
  const [busy, setBusy] = useState(false);

  const filtered = conversations.filter((conversation) => (filter === "all" ? true : conversation.status === filter));
  const selected = conversations.find((conversation) => conversation.id === selectedId) ?? filtered[0] ?? null;

  if (conversations.length === 0) {
    return <EmptyState icon={<MessageSquare size={18} />} title="상담 로그가 없습니다" description="예약 페이지의 AI 위젯에서 고객이 질문하면 실시간으로 기록됩니다." />;
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <div className="card overflow-hidden">
        <div className="flex items-center gap-1 border-b border-[var(--line)] p-2">
          {(["all", "HANDOFF", "CLOSED"] as const).map((value) => (
            <button key={value} type="button" onClick={() => setFilter(value)} className={cn("chip h-7", filter === value && "chip-active")}>
              {value === "all" ? "전체" : value === "HANDOFF" ? "연결 요청" : "종료"}
            </button>
          ))}
          <span className="ml-auto text-[10.5px] text-[var(--muted)]">{filtered.length}건</span>
        </div>
        <ul className="scrollbar-thin max-h-[600px] divide-y divide-[var(--line)] overflow-y-auto">
          {filtered.map((conversation) => {
            const last = conversation.messages[conversation.messages.length - 1];
            return (
              <li key={conversation.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(conversation.id)}
                  className={cn("w-full px-3 py-2.5 text-left transition-colors hover:bg-[var(--surface-2)]", selected?.id === conversation.id && "bg-[var(--surface-2)]")}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-[12px] font-semibold text-[var(--ink)]">{conversation.visitorName ?? "익명 방문자"}</span>
                    <span className="shrink-0 text-[10px] text-[var(--muted)]">{formatTime(new Date(conversation.lastMessageAt))}</span>
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-[var(--muted)]">{last?.content ?? "대화 없음"}</p>
                  <div className="mt-1 flex items-center gap-1">
                    <span className="text-[9.5px] text-[var(--muted)]">{conversation.messages.length}개 메시지</span>
                    {conversation.status === "HANDOFF" ? <Badge tone="warning">연결 요청</Badge> : null}
                    {conversation.afterHours ? <Badge tone="neutral">영업 외</Badge> : null}
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      </div>

      {selected ? (
        <div className="card flex flex-col overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--line)] px-5 py-3">
            <div>
              <p className="text-[13.5px] font-semibold text-[var(--ink)]">{selected.visitorName ?? "익명 방문자"}</p>
              <p className="text-[11px] text-[var(--muted)]">
                {formatDateKo(new Date(selected.startedAt))} {formatTime(new Date(selected.startedAt))} 시작 · {selected.messages.length}개 메시지
                {selected.phone ? ` · ${selected.phone}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-1.5">
              {selected.status === "HANDOFF" ? <Badge tone="warning" dot="bg-amber-500">상담원 연결 요청</Badge> : selected.status === "CLOSED" ? <Badge tone="neutral">종료</Badge> : <Badge tone="success" dot="bg-emerald-500">AI 응대 중</Badge>}
              <select
                value={selected.status}
                onChange={async (event) => {
                  setBusy(true);
                  await setConversationStatusAction(selected.id, event.target.value as "BOT" | "HANDOFF" | "CLOSED");
                  setBusy(false);
                  router.refresh();
                }}
                disabled={busy}
                className="field h-7 w-auto py-0 text-[11px]"
                aria-label="대화 상태"
              >
                <option value="BOT">AI 응대</option>
                <option value="HANDOFF">상담원 연결</option>
                <option value="CLOSED">종료</option>
              </select>
            </div>
          </div>

          <div className="scrollbar-thin max-h-[520px] flex-1 space-y-3 overflow-y-auto bg-[var(--surface-2)] px-4 py-4">
            {selected.messages.map((message) => {
              const isUser = message.role === "USER";
              return (
                <div key={message.id} className={cn("flex items-end gap-2", isUser ? "justify-end" : "justify-start")}>
                  {!isUser ? (
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--ink)] text-[var(--surface)]">
                      <Bot size={12} />
                    </span>
                  ) : null}
                  <div className={cn("max-w-[78%] rounded-2xl px-3 py-2 text-[12.5px] leading-relaxed", isUser ? "rounded-br-md bg-[var(--ink)] text-[var(--surface)]" : "rounded-bl-md border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)]")}>
                    <p className="whitespace-pre-wrap">{message.content}</p>
                    <p className={cn("mt-1 text-[9.5px]", isUser ? "text-white/50" : "text-[var(--muted)]")}>
                      {formatTime(new Date(message.createdAt))}
                      {message.intent ? ` · ${message.intent}` : ""}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-2 border-t border-[var(--line)] px-4 py-2.5 text-[11px] text-[var(--muted)]">
            {selected.tickets.length > 0 ? (
              <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400">
                <BellOff size={12} /> 티켓 {selected.tickets.length}건 ({selected.tickets[0].topic})
              </span>
            ) : (
              <span className="inline-flex items-center gap-1">
                <Check size={12} /> 상담원 티켓 없음
              </span>
            )}
            <span className="ml-auto inline-flex items-center gap-2">
              {selected.phone ? (
                <a href={`tel:${selected.phone}`} className="inline-flex items-center gap-1 text-[var(--brand)] hover:underline">
                  <Phone size={11} /> 전화
                </a>
              ) : null}
              <Link href={`/book/${tenantSlug}`} target="_blank" className="inline-flex items-center gap-1 text-[var(--brand)] hover:underline">
                위젯 열기 <ArrowUpRight size={11} />
              </Link>
            </span>
          </div>
        </div>
      ) : null}

      <div className="lg:col-span-2">
        <p className="flex items-center gap-1.5 text-[11px] text-[var(--muted)]">
          <RefreshCcw size={11} /> {assistantName}는 매장 지식베이스와 예약 데이터를 실시간으로 참조합니다.
          <User size={11} className="ml-2" /> 상담원 연결 요청은 티켓으로 저장되고 상단 배지로 알림됩니다.
        </p>
      </div>
    </div>
  );
}
