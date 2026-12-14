"use client";

import { Bot, CornerDownLeft, LoaderCircle, RotateCcw, Send, Sparkles } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Button, Card, CardHeader, Input, cn } from "@/components/ui";

type Reply = {
  reply: string;
  suggestions: string[];
  intent: string;
  action?: { type: string; label: string; href?: string };
  handoff: boolean;
  afterHours: boolean;
  sources: string[];
  model: string;
  afterHoursNote?: string;
};

type Turn = { role: "user" | "assistant"; content: string; meta?: Reply };

export function ChatSimulator({ tenantSlug, assistantName }: { tenantSlug: string; assistantName: string }) {
  const [sessionId] = useState(`sim-${Math.random().toString(36).slice(2, 10)}`);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, loading]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || loading) return;
    setError(null);
    setInput("");
    setTurns((current) => [...current, { role: "user", content: message }]);
    setLoading(true);
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tenantSlug,
          sessionId,
          message,
          history: turns.slice(-6).map((turn) => ({ role: turn.role, content: turn.content })),
        }),
      });
      const data = (await response.json()) as Reply & { error?: string };
      if (!response.ok) {
        setError(data.error ?? "응답을 생성하지 못했습니다.");
      } else {
        setTurns((current) => [...current, { role: "assistant", content: data.reply, meta: data }]);
      }
    } catch {
      setError("네트워크 오류가 발생했습니다.");
    } finally {
      setLoading(false);
    }
  }

  const lastMeta = [...turns].reverse().find((turn) => turn.role === "assistant")?.meta;

  return (
    <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
      <Card className="flex flex-col overflow-hidden">
        <CardHeader
          title="상담 시뮬레이터"
          description="고객이 보는 것과 동일한 응답을 확인합니다."
          icon={<Bot size={15} />}
          action={
            <Button size="xs" variant="ghost" onClick={() => setTurns([])}>
              <RotateCcw size={12} /> 초기화
            </Button>
          }
        />
        <div className="scrollbar-thin min-h-[380px] flex-1 space-y-3 overflow-y-auto bg-[var(--surface-2)] px-4 py-4">
          {turns.length === 0 ? (
            <div className="space-y-3">
              <div className="flex items-end gap-2">
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[var(--ink)] text-[var(--surface)]">
                  <Bot size={12} />
                </span>
                <div className="max-w-[80%] rounded-2xl rounded-bl-md border border-[var(--line)] bg-[var(--surface)] px-3 py-2 text-[12.5px] leading-relaxed text-[var(--ink)]">
                  안녕하세요, {assistantName}입니다. 예약·가격·주차·시술 전후 안내까지 바로 도와드릴게요.
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5 pl-8">
                {["오늘 예약 가능한 시간 있나요?", "가격 알려줘", "주차 되나요?"].map((suggestion) => (
                  <button key={suggestion} type="button" onClick={() => send(suggestion)} className="chip">
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          {turns.map((turn, index) => {
            const isUser = turn.role === "user";
            return (
              <div key={index} className={cn("flex items-end gap-2", isUser ? "justify-end" : "justify-start")}>
                {!isUser ? (
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--ink)] text-[var(--surface)]">
                    <Bot size={12} />
                  </span>
                ) : null}
                <div className={cn("max-w-[82%] rounded-2xl px-3 py-2 text-[12.5px] leading-relaxed", isUser ? "rounded-br-md bg-[var(--ink)] text-[var(--surface)]" : "rounded-bl-md border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)]")}>
                  <p className="whitespace-pre-wrap">{turn.content}</p>
                  {turn.meta?.afterHoursNote ? <p className="mt-1.5 border-t border-[var(--line)] pt-1.5 text-[10.5px] text-amber-600 dark:text-amber-400">{turn.meta.afterHoursNote}</p> : null}
                  {turn.meta?.action ? (
                    <Link href={turn.meta.action.href ?? "#"} target={turn.meta.action.href?.startsWith("http") ? "_blank" : undefined} className="mt-2 inline-flex items-center gap-1 rounded-lg bg-[var(--brand-soft)] px-2 py-1 text-[11px] font-semibold text-[var(--brand-ink)]">
                      {turn.meta.action.label} <CornerDownLeft size={10} />
                    </Link>
                  ) : null}
                </div>
              </div>
            );
          })}

          {loading ? (
            <div className="flex items-center gap-2 pl-8 text-[11px] text-[var(--muted)]">
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[var(--muted)]" />
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[var(--muted)]" style={{ animationDelay: "0.15s" }} />
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[var(--muted)]" style={{ animationDelay: "0.3s" }} />
              {assistantName}가 답변을 준비하고 있어요
            </div>
          ) : null}
          <div ref={bottomRef} />
        </div>

        {lastMeta && lastMeta.suggestions.length > 0 ? (
          <div className="flex flex-wrap gap-1.5 border-t border-[var(--line)] px-4 py-2">
            {lastMeta.suggestions.map((suggestion) => (
              <button key={suggestion} type="button" onClick={() => send(suggestion)} className="chip h-7">
                {suggestion}
              </button>
            ))}
          </div>
        ) : null}

        <form
          onSubmit={(event) => {
            event.preventDefault();
            void send(input);
          }}
          className="flex items-center gap-2 border-t border-[var(--line)] p-3"
        >
          <Input value={input} onChange={(event) => setInput(event.target.value)} placeholder="예: 내일 오후 3시 예약 가능해요?" className="h-9 text-[12.5px]" />
          <Button type="submit" size="sm" disabled={loading || !input.trim()}>
            {loading ? <LoaderCircle size={13} className="animate-spin" /> : <Send size={13} />} 전송
          </Button>
        </form>
        {error ? <p className="px-3 pb-2 text-[11.5px] text-rose-600">{error}</p> : null}
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader title="마지막 응답 분석" description="의도 · 근거 · 모델" icon={<Sparkles size={15} />} />
          {lastMeta ? (
            <dl className="space-y-2 px-4 py-3 text-[12px]">
              <div className="flex justify-between">
                <dt className="text-[var(--muted)]">분류된 의도</dt>
                <dd className="font-medium text-[var(--ink)]">{lastMeta.intent}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[var(--muted)]">응답 엔진</dt>
                <dd className="font-medium text-[var(--ink)]">{lastMeta.model === "llm" ? "LLM (지식베이스 근거)" : "규칙 기반 KB 엔진"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[var(--muted)]">영업시간</dt>
                <dd className="font-medium text-[var(--ink)]">{lastMeta.afterHours ? "영업 외" : "영업 중"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[var(--muted)]">상담원 연결</dt>
                <dd className="font-medium text-[var(--ink)]">{lastMeta.handoff ? "티켓 생성됨" : "불필요"}</dd>
              </div>
              {lastMeta.sources.length > 0 ? (
                <div>
                  <dt className="text-[var(--muted)]">참조한 FAQ</dt>
                  <dd className="mt-1 space-y-1">
                    {lastMeta.sources.map((source) => (
                      <p key={source} className="rounded bg-[var(--surface-2)] px-2 py-1 text-[11px] text-[var(--ink-soft)]">
                        {source}
                      </p>
                    ))}
                  </dd>
                </div>
              ) : null}
            </dl>
          ) : (
            <p className="px-4 py-6 text-[12px] text-[var(--muted)]">대화를 시작하면 의도 분석 결과가 표시됩니다.</p>
          )}
        </Card>

        <Card className="p-4">
          <p className="text-[11.5px] font-semibold text-[var(--ink)]">이 시뮬레이터가 실제로 검사하는 것</p>
          <ul className="mt-1.5 space-y-1 text-[11.5px] leading-relaxed text-[var(--muted)]">
            <li>· FAQ 키워드 매칭과 의도 분류 정확도</li>
            <li>· 예약 페이지 링크·예약금 정책 삽입</li>
            <li>· 영업시간 외 부재중 안내와 티켓 생성</li>
            <li>· (선택) OPENAI_API_KEY 설정 시 LLM 응답 + 폴백</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
