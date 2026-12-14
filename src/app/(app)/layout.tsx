import { redirect } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { getAuthContext } from "@/lib/auth";
import { db } from "@/lib/db";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const ctx = await getAuthContext();
  if (!ctx) redirect("/login");

  const [tickets, handoffs] = await Promise.all([
    db.supportTicket.count({ where: { tenantId: ctx.tenant.id, status: "OPEN" } }),
    db.conversation.count({ where: { tenantId: ctx.tenant.id, status: "HANDOFF" } }),
  ]);

  return (
    <AppShell
      user={ctx.user}
      tenant={ctx.tenant}
      role={ctx.role}
      tenants={ctx.tenants}
      badges={{ tickets, handoffs }}
    >
      {children}
    </AppShell>
  );
}
