"use client";

import { Bot, CalendarCheck, CornerDownLeft, LoaderCircle, MessageCircle, Send, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { cn } from "@/components/ui";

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
  error?: string;
};

type Turn = { role: "user" | "assistant"; content: string; meta?: Reply };

export function ChatWidget({
  tenantSlug,
  tenantName,
  assistantName,
  brandColor,
  starters,
}: {
  tenantSlug: string;
  tenantName: string;
  assistantName: string;
  brandColor: string;
  starters: string[];
}) {
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const key = `rf_chat_${tenantSlug}`;
    const existing = sessionStorage.getItem(key);
    const value = existing ?? `web-${Math.random().toString(36).slice(2, 10)}`;
    if (!existing) sessionStorage.setItem(key, value);
    setSessionId(value);
  }, [tenantSlug]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [turns, loading, open]);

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
          sessionId: sessionId || `web-${Date.now()}`,
          message,
          history: turns.slice(-6).map((turn) => ({ role: turn.role, content: turn.content })),
        }),
      });
      const data = (await response.json()) as Reply;
      if (!response.ok) {
        setError(data.error ?? "잠시 후 다시 시도해 주세요.");
        return;
      }
      setTurns((current) => [...current, { role: "assistant", content: data.reply, meta: data }]);
    } catch {
      setError("네트워크 오류가 발생했습니다.");
    } finally {
      setLoading(false);
    }
  }

  const lastMeta = [...turns].reverse().find((turn) => turn.role === "assistant")?.meta;

  return (
    <>
      {open ? (
        <div className="fixed bottom-4 right-4 z-[90] flex h-[560px] max-h-[calc(100vh-2rem)] w-[360px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] shadow-2xl shadow-black/20 animate-fade-up">
          <div className="flex items-center gap-2.5 px-4 py-3 text-white" style={{ background: brandColor }}>
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white/20">
              <Bot size={16} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold">{assistantName}</p>
              <p className="text-[10.5px] text-white/75">{tenantName} · 24시간 상담</p>
            </div>
            <button type="button" onClick={() => setOpen(false)} className="rounded-md p-1 text-white/80 hover:bg-white/15 hover:text-white" aria-label="상담 닫기">
              <X size={16} />
            </button>
          </div>

          <div ref={scrollRef} className="scrollbar-thin flex-1 space-y-3 overflow-y-auto bg-[var(--surface-2)] px-3 py-3">
            {turns.length === 0 ? (
              <div className="space-y-2">
                <div className="flex items-start gap-2">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-white" style={{ background: brandColor }}>
                    <Sparkles size={11} />
                  </span>
                  <div className="max-w-[82%] rounded-2xl rounded-tl-md border border-[var(--line)] bg-[var(--surface)] px-3 py-2 text-[12.5px] leading-relaxed text-[var(--ink)]">
                    안녕하세요, {tenantName} {assistantName}입니다. 예약·가격·주차·시술 전후 안내까지 바로 도와드릴게요.
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5 pl-8">
                  {starters.map((starter) => (
                    <button key={starter} type="button" onClick={() => send(starter)} className="chip h-7 text-[11px]">
                      {starter}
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
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-white" style={{ background: brandColor }}>
                      <Bot size={11} />
                    </span>
                  ) : null}
                  <div className={cn("max-w-[84%] rounded-2xl px-3 py-2 text-[12.5px] leading-relaxed", isUser ? "rounded-br-md bg-[var(--ink)] text-[var(--surface)]" : "rounded-tl-md border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)]")}>
                    <p className="whitespace-pre-wrap">{turn.content}</p>
                    {turn.meta?.afterHoursNote ? (
                      <p className="mt-1.5 rounded-md bg-amber-50 px-1.5 py-1 text-[10.5px] leading-relaxed text-amber-700 dark:bg-amber-500/10 dark:text-amber-300">{turn.meta.afterHoursNote}</p>
                    ) : null}
                    {turn.meta?.action ? (
                      <a
                        href={turn.meta.action.href ?? "#booking"}
                        className="mt-2 inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-white"
                        style={{ background: brandColor }}
                      >
                        <CalendarCheck size={11} /> {turn.meta.action.label}
                      </a>
                    ) : null}
                  </div>
                </div>
              );
            })}

            {loading ? (
              <div className="flex items-center gap-2 pl-8 text-[10.5px] text-[var(--muted)]">
                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[var(--muted)]" />
                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[var(--muted)]" style={{ animationDelay: "0.15s" }} />
                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[var(--muted)]" style={{ animationDelay: "0.3s" }} />
                답변을 준비하고 있어요
              </div>
            ) : null}
            {error ? <p className="pl-8 text-[10.5px] text-rose-600">{error}</p> : null}
          </div>

          {lastMeta && lastMeta.suggestions.length > 0 && !loading ? (
            <div className="flex gap-1.5 overflow-x-auto border-t border-[var(--line)] px-3 py-2">
              {lastMeta.suggestions.map((suggestion) => (
                <button key={suggestion} type="button" onClick={() => send(suggestion)} className="chip h-7 shrink-0 text-[10.5px]">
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
            className="flex items-center gap-2 border-t border-[var(--line)] p-2.5"
          >
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="궁금한 점을 물어보세요"
              className="h-9 flex-1 rounded-lg border border-[var(--line-strong)] bg-[var(--surface)] px-3 text-[12.5px] text-[var(--ink)] outline-none focus:border-[var(--brand)]"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="flex h-9 w-9 items-center justify-center rounded-lg text-white disabled:opacity-50"
              style={{ background: brandColor }}
              aria-label="전송"
            >
              {loading ? <LoaderCircle size={14} className="animate-spin" /> : <Send size={14} />}
            </button>
          </form>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed bottom-4 left-4 z-[90] flex items-center gap-2 rounded-full px-4 py-3 text-[13px] font-semibold text-white shadow-xl shadow-black/20 transition-transform hover:scale-[1.02] sm:left-auto sm:right-4"
          style={{ background: brandColor }}
        >
          <MessageCircle size={16} />
          <span className="hidden sm:block">AI 상담</span>
          <span className="absolute -right-0.5 -top-0.5 flex h-3 w-3">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex h-3 w-3 rounded-full bg-emerald-500" />
          </span>
        </button>
      )}
      <p className="sr-only">
        <CornerDownLeft size={0} />
      </p>
    </>
  );
}
