import { NextResponse } from "next/server";

import { runReminderJob } from "@/lib/notifications";

export const dynamic = "force-dynamic";

/**
 * Reminder scheduler endpoint.
 *   GET /api/cron/reminders?secret=...   (or Authorization: Bearer <CRON_SECRET>)
 * Idempotent — safe to call every 10 minutes from cron, Vercel Cron, or Render.
 */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const secret = process.env.CRON_SECRET;
  const provided = url.searchParams.get("secret") ?? request.headers.get("authorization")?.replace(/^Bearer\s+/i, "");

  if (secret && provided !== secret) {
    return NextResponse.json({ error: "unauthorized" }, { status: 401 });
  }

  const result = await runReminderJob();
  return NextResponse.json({
    ok: true,
    ranAt: new Date().toISOString(),
    sent: result.sent,
    skipped: result.skipped,
    perTenant: result.perTenant,
  });
}

export const POST = GET;
