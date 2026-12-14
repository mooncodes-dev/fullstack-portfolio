import { ServiceManager } from "@/components/service-manager";
import { Badge, ButtonLink, Card } from "@/components/ui";
import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { formatCurrency } from "@/lib/format";

export const metadata = { title: "서비스 · 가격" };

export default async function ServicesPage() {
  const ctx = await requireAuth();

  const [categories, services, bookings] = await Promise.all([
    db.serviceCategory.findMany({ where: { tenantId: ctx.tenant.id }, orderBy: { sortOrder: "asc" } }),
    db.service.findMany({
      where: { tenantId: ctx.tenant.id },
      include: { category: true, _count: { select: { staff: true, bookings: true } } },
      orderBy: [{ sortOrder: "asc" }, { price: "asc" }],
    }),
    db.booking.groupBy({ by: ["serviceId"], where: { tenantId: ctx.tenant.id, status: "COMPLETED" }, _count: { _all: true }, _sum: { price: true } }),
  ]);

  const revenueByService = new Map(bookings.map((row) => [row.serviceId, row._sum.price ?? 0]));
  const totalRevenue = [...revenueByService.values()].reduce((sum, value) => sum + value, 0);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">서비스 · 가격</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            {services.filter((service) => service.isActive).length}개 판매 중 · 전체 {services.length}개 · 누적 매출 {formatCurrency(totalRevenue)}
          </p>
        </div>
        <ButtonLink href={`/book/${ctx.tenant.slug}`} target="_blank" size="sm" variant="secondary">
          고객 화면 확인
        </ButtonLink>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {services
          .slice()
          .sort((a, b) => (revenueByService.get(b.id) ?? 0) - (revenueByService.get(a.id) ?? 0))
          .slice(0, 3)
          .map((service, index) => (
            <Card key={service.id} className="p-4">
              <div className="flex items-center justify-between">
                <Badge tone={index === 0 ? "brand" : "neutral"}>{index === 0 ? "매출 1위" : `${index + 1}위`}</Badge>
                <span className="text-[10.5px] text-[var(--muted)]">{service.category?.name ?? "미분류"}</span>
              </div>
              <p className="mt-2 text-[13.5px] font-semibold text-[var(--ink)]">{service.name}</p>
              <p className="mt-0.5 text-[17px] font-bold tabular-nums tracking-[-0.02em] text-[var(--ink)]">{formatCurrency(revenueByService.get(service.id) ?? 0)}</p>
              <p className="text-[11px] text-[var(--muted)]">{formatCurrency(service.price)} · {service._count.bookings}건 예약</p>
            </Card>
          ))}
      </div>

      <ServiceManager
        currency={ctx.tenant.currency}
        categories={categories.map((category) => ({ id: category.id, name: category.name }))}
        services={services.map((service) => ({
          id: service.id,
          name: service.name,
          description: service.description,
          durationMin: service.durationMin,
          bufferMin: service.bufferMin,
          price: service.price,
          depositRequired: service.depositRequired,
          isActive: service.isActive,
          categoryId: service.categoryId,
          categoryName: service.category?.name ?? "미분류",
          preparation: service.preparation,
          aftercare: service.aftercare,
          staffCount: service._count.staff,
          bookingCount: service._count.bookings,
        }))}
      />
    </div>
  );
}
