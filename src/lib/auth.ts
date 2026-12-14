import "server-only";

import { createHmac, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { db } from "@/lib/db";
import { verifyPassword } from "@/lib/password";

const COOKIE_NAME = "rf_session";
const MAX_AGE_SECONDS = 60 * 60 * 24 * 14;

type SessionPayload = {
  userId: string;
  tenantId: string;
  iat: number;
};

function secret(): string {
  return process.env.AUTH_SECRET || "reserveflow-dev-secret";
}

function sign(value: string): string {
  return createHmac("sha256", secret()).update(value).digest("base64url");
}

function encode(payload: SessionPayload): string {
  const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return `${body}.${sign(body)}`;
}

function decode(token: string | undefined): SessionPayload | null {
  if (!token) return null;
  const [body, signature] = token.split(".");
  if (!body || !signature) return null;
  const expected = sign(body);
  const a = Buffer.from(signature);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !timingSafeEqual(a, b)) return null;
  try {
    const parsed = JSON.parse(Buffer.from(body, "base64url").toString("utf8")) as SessionPayload;
    if (!parsed.userId || !parsed.tenantId) return null;
    if (Date.now() / 1000 - parsed.iat > MAX_AGE_SECONDS) return null;
    return parsed;
  } catch {
    return null;
  }
}

export async function createSession(userId: string, tenantId: string): Promise<void> {
  const store = await cookies();
  store.set(COOKIE_NAME, encode({ userId, tenantId, iat: Math.floor(Date.now() / 1000) }), {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: MAX_AGE_SECONDS,
  });
}

export async function destroySession(): Promise<void> {
  const store = await cookies();
  store.delete(COOKIE_NAME);
}

export const getSession = cache(async (): Promise<SessionPayload | null> => {
  const store = await cookies();
  return decode(store.get(COOKIE_NAME)?.value);
});

export type AuthContext = {
  user: { id: string; email: string; name: string };
  tenant: {
    id: string;
    slug: string;
    name: string;
    businessType: string;
    brandColor: string;
    timezone: string;
    currency: string;
  };
  membership: { id: string; role: string };
  role: "OWNER" | "MANAGER" | "STAFF";
  staffId: string | null;
  tenants: { id: string; name: string; slug: string; role: string }[];
};

/** The signed-in user plus the store they are currently working in. */
export const getAuthContext = cache(async (): Promise<AuthContext | null> => {
  const session = await getSession();
  if (!session) return null;

  const [user, membership] = await Promise.all([
    db.user.findUnique({ where: { id: session.userId } }),
    db.membership.findUnique({
      where: { userId_tenantId: { userId: session.userId, tenantId: session.tenantId } },
      include: { tenant: true },
    }),
  ]);
  if (!user || !membership) return null;

  const [memberships, staff] = await Promise.all([
    db.membership.findMany({
      where: { userId: user.id },
      include: { tenant: { select: { id: true, name: true, slug: true } } },
      orderBy: { tenant: { createdAt: "asc" } },
    }),
    db.staff.findFirst({
      where: { tenantId: membership.tenantId, userId: user.id },
      select: { id: true },
    }),
  ]);

  return {
    user: { id: user.id, email: user.email, name: user.name },
    tenant: {
      id: membership.tenant.id,
      slug: membership.tenant.slug,
      name: membership.tenant.name,
      businessType: membership.tenant.businessType,
      brandColor: membership.tenant.brandColor,
      timezone: membership.tenant.timezone,
      currency: membership.tenant.currency,
    },
    membership: { id: membership.id, role: membership.role },
    role: membership.role as "OWNER" | "MANAGER" | "STAFF",
    staffId: staff?.id ?? null,
    tenants: memberships.map((m) => ({
      id: m.tenant.id,
      name: m.tenant.name,
      slug: m.tenant.slug,
      role: m.role,
    })),
  };
});

export async function requireAuth(): Promise<AuthContext> {
  const ctx = await getAuthContext();
  if (!ctx) redirect("/login");
  return ctx;
}

export async function requireOwner(): Promise<AuthContext> {
  const ctx = await requireAuth();
  if (ctx.role !== "OWNER") redirect("/app/dashboard?denied=owner");
  return ctx;
}

export async function authenticate(
  email: string,
  password: string,
): Promise<{ ok: true; userId: string; tenantId: string } | { ok: false; error: string }> {
  const user = await db.user.findUnique({
    where: { email: email.trim().toLowerCase() },
    include: { memberships: { orderBy: { tenant: { createdAt: "asc" } } } },
  });
  if (!user || !verifyPassword(password, user.passwordHash)) {
    return { ok: false, error: "이메일 또는 비밀번호가 올바르지 않습니다." };
  }
  const first = user.memberships[0];
  if (!first) return { ok: false, error: "접근 가능한 매장이 없습니다. 관리자에게 문의하세요." };
  return { ok: true, userId: user.id, tenantId: first.tenantId };
}
