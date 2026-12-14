import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { CrmBoard, type CrmLead } from "@/components/crm/crm-board";

export const metadata = { title: "CRM 파이프라인" };

export default async function CrmPage({
  searchParams,
}: {
  searchParams: Promise<{ stage?: string; new?: string }>;
}) {
  const params = await searchParams;
  const ctx = await requireAuth();

  const [leads, staff, services] = await Promise.all([
    db.lead.findMany({
      where: { tenantId: ctx.tenant.id },
      include: {
        customer: { select: { id: true, name: true, visitCount: true, totalSpent: true, tags: true } },
        interest: { select: { id: true, name: true, price: true } },
        owner: { select: { id: true, name: true, color: true } },
        activities: { orderBy: { createdAt: "desc" }, take: 1 },
        _count: { select: { activities: true } },
      },
      orderBy: [{ updatedAt: "desc" }],
    }),
    db.staff.findMany({ where: { tenantId: ctx.tenant.id, isActive: true }, select: { id: true, name: true, color: true } }),
    db.service.findMany({ where: { tenantId: ctx.tenant.id, isActive: true }, select: { id: true, name: true, price: true }, orderBy: { price: "desc" } }),
  ]);

  const serialized: CrmLead[] = leads.map((lead) => ({
    id: lead.id,
    name: lead.name,
    phone: lead.phone,
    stage: lead.stage,
    source: lead.source,
    value: lead.value,
    note: lead.note,
    nextActionAt: lead.nextActionAt?.toISOString() ?? null,
    lastContactAt: lead.lastContactAt?.toISOString() ?? null,
    updatedAt: lead.updatedAt.toISOString(),
    customerId: lead.customer?.id ?? null,
    visitCount: lead.customer?.visitCount ?? 0,
    totalSpent: lead.customer?.totalSpent ?? 0,
    interestName: lead.interest?.name ?? null,
    interestId: lead.interest?.id ?? null,
    ownerId: lead.owner?.id ?? null,
    ownerName: lead.owner?.name ?? null,
    ownerColor: lead.owner?.color ?? null,
    lastActivity: lead.activities[0]?.body ?? null,
    activityCount: lead._count.activities,
  }));

  return (
    <CrmBoard
      initialLeads={serialized}
      staff={staff}
      services={services}
      stageFilter={params.stage ?? null}
      autoOpenNew={params.new === "1"}
      currentUserName={ctx.user.name}
    />
  );
}
