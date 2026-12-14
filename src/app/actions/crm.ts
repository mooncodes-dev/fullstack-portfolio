"use server";

import { revalidatePath } from "next/cache";

import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { normalizePhone } from "@/lib/format";
import { LEAD_STAGES, type LeadStage } from "@/lib/constants";

export type LeadState = { ok: boolean; error?: string; message?: string };

function refresh() {
  revalidatePath("/app/crm");
  revalidatePath("/app/dashboard");
  revalidatePath("/app/customers");
}

export async function moveLeadAction(leadId: string, stage: string): Promise<LeadState> {
  const ctx = await requireAuth();
  if (!LEAD_STAGES.includes(stage as LeadStage)) return { ok: false, error: "알 수 없는 단계입니다." };
  const lead = await db.lead.findFirst({ where: { id: leadId, tenantId: ctx.tenant.id } });
  if (!lead) return { ok: false, error: "리드를 찾을 수 없습니다." };
  if (lead.stage === stage) return { ok: true };

  await db.lead.update({
    where: { id: leadId },
    data: {
      stage,
      lastContactAt: new Date(),
      activities: {
        create: {
          type: "STAGE",
          body: `단계 이동: ${stageLabel(lead.stage)} → ${stageLabel(stage)}`,
          actor: ctx.user.name,
        },
      },
    },
  });
  refresh();
  return { ok: true };
}

function stageLabel(stage: string): string {
  const labels: Record<string, string> = {
    NEW: "신규 문의",
    CONFIRMED: "예약 확정",
    VISITED: "방문 완료",
    CHURNED: "노쇼/취소",
    CARE: "재방문 케어",
  };
  return labels[stage] ?? stage;
}

export async function addLeadNoteAction(leadId: string, body: string): Promise<LeadState> {
  const ctx = await requireAuth();
  const text = body.trim();
  if (text.length < 1) return { ok: false, error: "메모를 입력해 주세요." };
  const lead = await db.lead.findFirst({ where: { id: leadId, tenantId: ctx.tenant.id } });
  if (!lead) return { ok: false, error: "리드를 찾을 수 없습니다." };

  await db.lead.update({
    where: { id: leadId },
    data: {
      lastContactAt: new Date(),
      activities: { create: { type: "NOTE", body: text.slice(0, 800), actor: ctx.user.name } },
    },
  });
  refresh();
  return { ok: true, message: "상담 이력을 저장했습니다." };
}

export async function updateLeadAction(input: {
  leadId: string;
  ownerId?: string | null;
  value?: number;
  nextActionAt?: string | null;
  note?: string;
}): Promise<LeadState> {
  const ctx = await requireAuth();
  const lead = await db.lead.findFirst({ where: { id: input.leadId, tenantId: ctx.tenant.id } });
  if (!lead) return { ok: false, error: "리드를 찾을 수 없습니다." };

  await db.lead.update({
    where: { id: lead.id },
    data: {
      ownerId: input.ownerId ?? undefined,
      value: typeof input.value === "number" ? input.value : undefined,
      nextActionAt: input.nextActionAt ? new Date(input.nextActionAt) : input.nextActionAt === null ? null : undefined,
      note: input.note !== undefined ? input.note.slice(0, 500) : undefined,
    },
  });
  refresh();
  return { ok: true, message: "리드 정보를 저장했습니다." };
}

export async function createLeadAction(formData: FormData): Promise<LeadState> {
  const ctx = await requireAuth();
  const name = String(formData.get("name") ?? "").trim();
  const phone = normalizePhone(String(formData.get("phone") ?? ""));
  const note = String(formData.get("note") ?? "").trim();
  const source = String(formData.get("source") ?? "PORTAL");
  const stage = String(formData.get("stage") ?? "NEW");
  const interestId = String(formData.get("interestId") ?? "") || null;
  const ownerId = String(formData.get("ownerId") ?? "") || null;
  const valueRaw = Number(String(formData.get("value") ?? "0").replace(/[^\d]/g, ""));

  if (name.length < 2) return { ok: false, error: "이름을 2자 이상 입력해 주세요." };
  if (phone.length < 9) return { ok: false, error: "연락처를 정확히 입력해 주세요." };
  if (!LEAD_STAGES.includes(stage as LeadStage)) return { ok: false, error: "단계를 선택해 주세요." };

  let customerId: string | null = null;
  const customer = await db.customer.findUnique({ where: { tenantId_phone: { tenantId: ctx.tenant.id, phone } } });
  if (customer) customerId = customer.id;

  await db.lead.create({
    data: {
      tenantId: ctx.tenant.id,
      name,
      phone,
      note: note || null,
      source,
      stage,
      customerId,
      interestId,
      ownerId,
      value: Number.isFinite(valueRaw) ? valueRaw : 0,
      activities: { create: { type: "NOTE", body: note || "리드 생성", actor: ctx.user.name } },
    },
  });
  refresh();
  return { ok: true, message: "리드를 추가했습니다." };
}

export async function updateCustomerMemoAction(customerId: string, memo: string): Promise<LeadState> {
  const ctx = await requireAuth();
  const customer = await db.customer.findFirst({ where: { id: customerId, tenantId: ctx.tenant.id } });
  if (!customer) return { ok: false, error: "고객을 찾을 수 없습니다." };
  await db.customer.update({ where: { id: customerId }, data: { memo: memo.slice(0, 1000) } });
  revalidatePath(`/app/customers/${customerId}`);
  refresh();
  return { ok: true, message: "고객 메모를 저장했습니다." };
}

export async function updateCustomerTagsAction(customerId: string, tags: string): Promise<LeadState> {
  const ctx = await requireAuth();
  const customer = await db.customer.findFirst({ where: { id: customerId, tenantId: ctx.tenant.id } });
  if (!customer) return { ok: false, error: "고객을 찾을 수 없습니다." };
  const cleaned = tags
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean)
    .slice(0, 6)
    .join(",");
  await db.customer.update({ where: { id: customerId }, data: { tags: cleaned } });
  revalidatePath(`/app/customers/${customerId}`);
  refresh();
  return { ok: true, message: "태그를 저장했습니다." };
}
