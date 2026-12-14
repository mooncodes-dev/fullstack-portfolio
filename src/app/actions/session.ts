"use server";

import { redirect } from "next/navigation";

import { authenticate, createSession, destroySession, getSession } from "@/lib/auth";
import { db } from "@/lib/db";

export async function loginAction(_prev: { error?: string } | null, formData: FormData): Promise<{ error?: string }> {
  const email = String(formData.get("email") ?? "");
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "이메일과 비밀번호를 입력해 주세요." };

  const result = await authenticate(email, password);
  if (!result.ok) return { error: result.error };

  await createSession(result.userId, result.tenantId);
  redirect("/app/dashboard");
}

export async function logoutAction(): Promise<void> {
  await destroySession();
  redirect("/login");
}

export async function switchTenantAction(formData: FormData): Promise<void> {
  const tenantId = String(formData.get("tenantId") ?? "");
  const session = await getSession();
  if (!session) redirect("/login");
  if (!tenantId) redirect("/app/dashboard");

  const membership = await db.membership.findUnique({
    where: { userId_tenantId: { userId: session.userId, tenantId } },
  });
  if (!membership) redirect("/app/dashboard?denied=tenant");

  await createSession(session.userId, tenantId);
  redirect("/app/dashboard");
}
