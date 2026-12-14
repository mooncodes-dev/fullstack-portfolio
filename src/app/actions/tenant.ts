"use server";

import { redirect } from "next/navigation";

import { requireAuth, createSession } from "@/lib/auth";
import { db } from "@/lib/db";
import { hashPassword } from "@/lib/password";
import { bootstrapTenant, slugify } from "@/lib/tenant-setup";

export type SignupState = { error?: string } | null;

function validate(input: { ownerName: string; email: string; password: string; storeName: string; phone: string; address: string }): string | null {
  if (input.ownerName.trim().length < 2) return "이름을 2자 이상 입력해 주세요.";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(input.email)) return "올바른 이메일 주소를 입력해 주세요.";
  if (input.password.length < 8) return "비밀번호는 8자 이상으로 설정해 주세요.";
  if (input.storeName.trim().length < 2) return "매장 이름을 2자 이상 입력해 주세요.";
  if (input.phone.replace(/\D/g, "").length < 9) return "연락처를 정확히 입력해 주세요.";
  if (input.address.trim().length < 4) return "주소를 입력해 주세요.";
  return null;
}

async function uniqueSlug(name: string): Promise<string> {
  const base = slugify(name) || "store";
  let candidate = base;
  let index = 1;
  // Slugs are the public booking URL, so keep them readable and short.
  while (await db.tenant.findUnique({ where: { slug: candidate } })) {
    index += 1;
    candidate = `${base.slice(0, 32)}-${index}`;
  }
  return candidate;
}

export async function signupAction(_prev: SignupState, formData: FormData): Promise<SignupState> {
  const businessType = String(formData.get("businessType") ?? "BEAUTY");
  const input = {
    ownerName: String(formData.get("ownerName") ?? "").trim(),
    email: String(formData.get("email") ?? "").trim().toLowerCase(),
    password: String(formData.get("password") ?? ""),
    storeName: String(formData.get("storeName") ?? "").trim(),
    phone: String(formData.get("phone") ?? "").trim(),
    address: String(formData.get("address") ?? "").trim(),
  };

  const error = validate(input);
  if (error) return { error };

  const existing = await db.user.findUnique({ where: { email: input.email } });
  if (existing) return { error: "이미 가입된 이메일입니다. 로그인해 주세요." };

  const slug = await uniqueSlug(input.storeName);
  const user = await db.user.create({
    data: { email: input.email, name: input.ownerName, passwordHash: hashPassword(input.password) },
  });

  const { tenantId } = await bootstrapTenant({
    name: input.storeName,
    slug,
    businessType,
    phone: input.phone,
    address: input.address,
    ownerUserId: user.id,
    ownerName: input.ownerName,
  });

  await createSession(user.id, tenantId);
  redirect("/app/dashboard?welcome=1");
}

export async function addTenantAction(_prev: SignupState, formData: FormData): Promise<SignupState> {
  const ctx = await requireAuth();
  if (ctx.role !== "OWNER") return { error: "대표 계정만 매장을 추가할 수 있습니다." };

  const businessType = String(formData.get("businessType") ?? "BEAUTY");
  const storeName = String(formData.get("storeName") ?? "").trim();
  const phone = String(formData.get("phone") ?? "").trim();
  const address = String(formData.get("address") ?? "").trim();
  if (storeName.length < 2) return { error: "매장 이름을 2자 이상 입력해 주세요." };
  if (phone.replace(/\D/g, "").length < 9) return { error: "연락처를 정확히 입력해 주세요." };
  if (address.length < 4) return { error: "주소를 입력해 주세요." };

  const slug = await uniqueSlug(storeName);
  const { tenantId } = await bootstrapTenant({
    name: storeName,
    slug,
    businessType,
    phone,
    address,
    ownerUserId: ctx.user.id,
    ownerName: ctx.user.name,
  });

  await createSession(ctx.user.id, tenantId);
  redirect("/app/settings?tab=workspace&created=1");
}
