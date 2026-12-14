"use server";

import { revalidatePath } from "next/cache";

import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { maskForLog, renderTemplate, runReminderJob, sendNotification } from "@/lib/notifications";

export type NotificationState = { ok: boolean; error?: string; message?: string };

export async function toggleRuleAction(ruleId: string, enabled: boolean): Promise<NotificationState> {
  const ctx = await requireAuth();
  await db.notificationRule.updateMany({ where: { id: ruleId, tenantId: ctx.tenant.id }, data: { enabled } });
  revalidatePath("/app/messages");
  return { ok: true };
}

export async function saveRuleAction(formData: FormData): Promise<NotificationState> {
  const ctx = await requireAuth();
  const id = String(formData.get("id") ?? "");
  const template = String(formData.get("template") ?? "").trim();
  const channel = String(formData.get("channel") ?? "ALIMTALK");
  const offsetMinutes = Math.max(0, Number(formData.get("offsetMinutes") ?? 0) || 0);
  if (template.length < 5) return { ok: false, error: "템플릿을 5자 이상 입력해 주세요." };
  if (!id) return { ok: false, error: "규칙을 찾을 수 없습니다." };

  await db.notificationRule.updateMany({
    where: { id, tenantId: ctx.tenant.id },
    data: { template, channel, offsetMinutes },
  });
  revalidatePath("/app/messages");
  return { ok: true, message: "템플릿을 저장했습니다." };
}

export async function createRuleAction(formData: FormData): Promise<NotificationState> {
  const ctx = await requireAuth();
  const kind = String(formData.get("kind") ?? "CARE");
  const template = String(formData.get("template") ?? "").trim();
  if (template.length < 5) return { ok: false, error: "템플릿을 입력해 주세요." };
  await db.notificationRule.create({
    data: {
      tenantId: ctx.tenant.id,
      kind,
      channel: String(formData.get("channel") ?? "ALIMTALK"),
      offsetMinutes: Math.max(0, Number(formData.get("offsetMinutes") ?? 0) || 0),
      template,
      enabled: true,
    },
  });
  revalidatePath("/app/messages");
  return { ok: true, message: "자동 발송 규칙을 추가했습니다." };
}

export async function deleteRuleAction(ruleId: string): Promise<NotificationState> {
  const ctx = await requireAuth();
  await db.notificationRule.deleteMany({ where: { id: ruleId, tenantId: ctx.tenant.id } });
  revalidatePath("/app/messages");
  return { ok: true, message: "규칙을 삭제했습니다." };
}

export async function runReminderJobAction(): Promise<NotificationState> {
  const ctx = await requireAuth();
  const result = await runReminderJob();
  revalidatePath("/app/messages");
  revalidatePath("/app/dashboard");
  const mine = result.perTenant.find((entry) => entry.tenantId === ctx.tenant.id)?.sent ?? 0;
  return { ok: true, message: `리마인더 점검 완료 — 이 매장 ${mine}건 발송 (전체 ${result.sent}건)` };
}

export async function sendTestMessageAction(formData: FormData): Promise<NotificationState> {
  const ctx = await requireAuth();
  const phone = String(formData.get("phone") ?? "").trim();
  const template = String(formData.get("template") ?? "").trim();
  if (phone.replace(/\D/g, "").length < 9) return { ok: false, error: "받는 번호를 확인해 주세요." };
  if (template.length < 2) return { ok: false, error: "내용을 입력해 주세요." };

  const tenant = await db.tenant.findUnique({ where: { id: ctx.tenant.id } });
  if (!tenant) return { ok: false, error: "매장을 찾을 수 없습니다." };

  const result = await sendNotification({
    tenantId: tenant.id,
    channel: String(formData.get("channel") ?? "ALIMTALK"),
    kind: "CUSTOM",
    recipient: phone,
    template,
    vars: {
      매장명: tenant.name,
      고객명: String(formData.get("name") ?? "고객"),
      서비스: "테스트 시술",
      담당자: ctx.user.name,
      날짜: "12월 20일 (토)",
      시간: "14:00",
      예약번호: "RF-TEST01",
      주소: tenant.address,
      연락처: tenant.phone,
    },
  });

  revalidatePath("/app/messages");
  return result.status === "SENT"
    ? { ok: true, message: `${maskForLog(phone)} 로 테스트 발송했습니다.` }
    : { ok: false, error: "발송에 실패했습니다." };
}

export async function resendLogAction(logId: string): Promise<NotificationState> {
  const ctx = await requireAuth();
  const log = await db.notificationLog.findFirst({ where: { id: logId, tenantId: ctx.tenant.id } });
  if (!log) return { ok: false, error: "로그를 찾을 수 없습니다." };
  const body = renderTemplate(log.template, { 매장명: ctx.tenant.name, 예약번호: "", 날짜: "", 시간: "" });
  await sendNotification({
    tenantId: ctx.tenant.id,
    bookingId: log.bookingId ?? undefined,
    customerId: log.customerId ?? undefined,
    channel: log.channel,
    kind: log.kind,
    recipient: log.recipient,
    template: body,
    vars: {},
  });
  revalidatePath("/app/messages");
  return { ok: true, message: "재발송했습니다." };
}
