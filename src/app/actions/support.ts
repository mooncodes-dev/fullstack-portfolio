"use server";

import { revalidatePath } from "next/cache";

import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";

export type SupportState = { ok: boolean; error?: string; message?: string };

export async function setConversationStatusAction(conversationId: string, status: "BOT" | "HANDOFF" | "CLOSED"): Promise<SupportState> {
  const ctx = await requireAuth();
  const conversation = await db.conversation.findFirst({ where: { id: conversationId, tenantId: ctx.tenant.id } });
  if (!conversation) return { ok: false, error: "대화를 찾을 수 없습니다." };
  await db.conversation.update({ where: { id: conversationId }, data: { status, resolved: status === "CLOSED" } });
  revalidatePath("/app/assistant");
  return { ok: true, message: status === "CLOSED" ? "대화를 종료했습니다." : status === "HANDOFF" ? "상담원 연결로 표시했습니다." : "AI 응대로 되돌렸습니다." };
}

export async function setTicketStatusAction(ticketId: string, status: "OPEN" | "ANSWERED" | "CLOSED"): Promise<SupportState> {
  const ctx = await requireAuth();
  const ticket = await db.supportTicket.findFirst({ where: { id: ticketId, tenantId: ctx.tenant.id } });
  if (!ticket) return { ok: false, error: "티켓을 찾을 수 없습니다." };
  await db.supportTicket.update({
    where: { id: ticketId },
    data: { status, answeredAt: status === "ANSWERED" ? new Date() : ticket.answeredAt },
  });
  revalidatePath("/app/assistant");
  return { ok: true, message: status === "ANSWERED" ? "답변 완료로 처리했습니다." : "티켓 상태를 변경했습니다." };
}
