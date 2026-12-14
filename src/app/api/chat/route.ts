import { NextResponse } from "next/server";

import { generateReply } from "@/lib/chat-engine";
import { db } from "@/lib/db";
import { isOpenAt } from "@/lib/notifications";

export const dynamic = "force-dynamic";

type Body = {
  tenantSlug?: string;
  sessionId?: string;
  message?: string;
  history?: { role: "user" | "assistant"; content: string }[];
  visitor?: { name?: string; phone?: string };
};

export async function POST(request: Request) {
  let body: Body;
  try {
    body = (await request.json()) as Body;
  } catch {
    return NextResponse.json({ error: "요청 형식이 올바르지 않습니다." }, { status: 400 });
  }

  const tenantSlug = body.tenantSlug?.trim();
  const message = body.message?.trim();
  const sessionId = body.sessionId?.trim();
  if (!tenantSlug || !message || !sessionId) {
    return NextResponse.json({ error: "tenantSlug, sessionId, message가 필요합니다." }, { status: 400 });
  }
  if (message.length > 1000) {
    return NextResponse.json({ error: "메시지가 너무 깁니다." }, { status: 400 });
  }

  const tenant = await db.tenant.findUnique({ where: { slug: tenantSlug } });
  if (!tenant) return NextResponse.json({ error: "매장을 찾을 수 없습니다." }, { status: 404 });

  const openState = await isOpenAt(tenant.id, new Date());

  let conversation = await db.conversation.findUnique({ where: { sessionId } });
  if (!conversation) {
    conversation = await db.conversation.create({
      data: {
        tenantId: tenant.id,
        sessionId,
        visitorName: body.visitor?.name ?? null,
        phone: body.visitor?.phone ?? null,
        afterHours: !openState.open,
      },
    });
  }

  await db.message.create({
    data: { conversationId: conversation.id, role: "USER", content: message },
  });

  const reply = await generateReply({
    tenantId: tenant.id,
    message,
    history: body.history ?? [],
  });

  await db.message.create({
    data: {
      conversationId: conversation.id,
      role: "ASSISTANT",
      content: reply.reply,
      intent: reply.intent,
    },
  });

  await db.conversation.update({
    where: { id: conversation.id },
    data: {
      lastMessageAt: new Date(),
      afterHours: !openState.open,
      status: reply.handoff ? "HANDOFF" : conversation.status === "CLOSED" ? "BOT" : conversation.status,
      visitorName: body.visitor?.name ?? conversation.visitorName,
      phone: body.visitor?.phone ?? conversation.phone,
    },
  });

  if (reply.handoff) {
    const existing = await db.supportTicket.findFirst({
      where: { conversationId: conversation.id, status: "OPEN" },
    });
    if (!existing) {
      await db.supportTicket.create({
        data: {
          tenantId: tenant.id,
          conversationId: conversation.id,
          name: body.visitor?.name ?? conversation.visitorName,
          phone: body.visitor?.phone ?? conversation.phone,
          topic: reply.afterHours ? "영업시간 외 상담원 연결 요청" : "상담원 연결 요청",
          message,
          priority: reply.afterHours ? "NORMAL" : "HIGH",
        },
      });
    }
  }

  return NextResponse.json({
    ...reply,
    conversationId: conversation.id,
    open: openState.open,
    closedReason: openState.reason ?? null,
  });
}
