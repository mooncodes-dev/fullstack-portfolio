"use client";

import { Check, LoaderCircle, Phone } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { setTicketStatusAction } from "@/app/actions/support";
import { Badge, Button, Card, EmptyState, cn } from "@/components/ui";
import { formatTimeKo, formatDateKo } from "@/lib/time";

type Ticket = {
  id: string;
  name: string | null;
  phone: string | null;
  topic: string;
  message: string;
  status: string;
  priority: string;
  createdAt: string;
  conversationId: string | null;
};

export function TicketList({ tickets }: { tickets: Ticket[] }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [filter, setFilter] = useState<"ALL" | "OPEN" | "ANSWERED">("ALL");

  const filtered = tickets.filter((ticket) => (filter === "ALL" ? true : ticket.status === filter));

  if (tickets.length === 0) {
    return <EmptyState icon={<Check size={18} />} title="상담원 티켓이 없습니다" description="AI가 해결하지 못한 문의는 상담원 연결 요청 시 자동으로 티켓이 생성됩니다." />;
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-1.5">
        {(["ALL", "OPEN", "ANSWERED"] as const).map((value) => (
          <button key={value} type="button" onClick={() => setFilter(value)} className={cn("chip h-7", filter === value && "chip-active")}>
            {value === "ALL" ? "전체" : value === "OPEN" ? "미처리" : "답변 완료"}
          </button>
        ))}
      </div>

      {filtered.map((ticket) => (
        <Card key={ticket.id} className="p-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <p className="text-[13px] font-semibold text-[var(--ink)]">{ticket.topic}</p>
                <Badge tone={ticket.status === "OPEN" ? "warning" : ticket.status === "ANSWERED" ? "success" : "neutral"}>
                  {ticket.status === "OPEN" ? "미처리" : ticket.status === "ANSWERED" ? "답변 완료" : "종료"}
                </Badge>
                {ticket.priority !== "NORMAL" ? <Badge tone="danger">긴급</Badge> : null}
              </div>
              <p className="mt-1 whitespace-pre-wrap text-[12.5px] text-[var(--ink-soft)]">{ticket.message}</p>
              <p className="mt-1.5 text-[11px] text-[var(--muted)]">
                {ticket.name ?? "익명"} {ticket.phone ? `· ${ticket.phone}` : ""} · {formatDateKo(new Date(ticket.createdAt))} {formatTimeKo(new Date(ticket.createdAt))}
              </p>
            </div>
            <div className="flex gap-2">
              {ticket.phone ? (
                <a href={`tel:${ticket.phone}`} className="inline-flex h-8 items-center gap-1 rounded-lg border border-[var(--line-strong)] px-2.5 text-[12px] font-semibold text-[var(--ink)]">
                  <Phone size={12} /> 전화
                </a>
              ) : null}
              {ticket.status !== "ANSWERED" ? (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busy === ticket.id}
                  onClick={async () => {
                    setBusy(ticket.id);
                    await setTicketStatusAction(ticket.id, "ANSWERED");
                    setBusy(null);
                    router.refresh();
                  }}
                >
                  {busy === ticket.id ? <LoaderCircle size={13} className="animate-spin" /> : <Check size={13} />} 처리 완료
                </Button>
              ) : null}
            </div>
          </div>
        </Card>
      ))}
    </div>
  );
}
