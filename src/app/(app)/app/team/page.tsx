import { TeamManager } from "@/components/team-manager";
import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { kstInstant, todayKey } from "@/lib/time";

export const metadata = { title: "팀 · 근무표" };

export default async function TeamPage() {
  const ctx = await requireAuth();
  const monthStartKey = `${todayKey().slice(0, 7)}-01`;
  const monthStart = kstInstant(monthStartKey);

  const [staff, services, memberships, bookings] = await Promise.all([
    db.staff.findMany({
      where: { tenantId: ctx.tenant.id },
      include: { services: true, staffHours: { orderBy: { weekday: "asc" } } },
      orderBy: [{ sortOrder: "asc" }, { createdAt: "asc" }],
    }),
    db.service.findMany({ where: { tenantId: ctx.tenant.id, isActive: true }, select: { id: true, name: true }, orderBy: { sortOrder: "asc" } }),
    db.membership.findMany({
      where: { tenantId: ctx.tenant.id },
      include: { user: { select: { id: true, name: true, email: true } } },
      orderBy: { role: "asc" },
    }),
    db.booking.findMany({
      where: { tenantId: ctx.tenant.id, startAt: { gte: monthStart }, status: { in: ["COMPLETED", "CONFIRMED", "PENDING"] } },
      select: { staffId: true, status: true, price: true, startAt: true },
    }),
  ]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">팀 · 근무표</h1>
        <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
          담당자 {staff.length}명 · 활성 {staff.filter((member) => member.isActive).length}명 · 이번 달 예약 {bookings.length}건
        </p>
      </div>

      <TeamManager
        canManage={ctx.role === "OWNER"}
        services={services}
        members={memberships.map((membership) => ({
          id: membership.id,
          name: membership.user.name,
          email: membership.user.email,
          role: membership.role,
          isSelf: membership.user.id === ctx.user.id,
        }))}
        staff={staff.map((member) => {
          const own = bookings.filter((booking) => booking.staffId === member.id);
          return {
            id: member.id,
            name: member.name,
            title: member.title,
            phone: member.phone,
            email: member.email,
            color: member.color,
            bio: member.bio,
            isActive: member.isActive,
            serviceIds: member.services.map((service) => service.serviceId),
            hours: member.staffHours.map((hour) => ({ weekday: hour.weekday, startTime: hour.startTime, endTime: hour.endTime, isOff: hour.isOff })),
            upcomingCount: own.filter((booking) => booking.startAt >= new Date()).length || own.length,
            monthRevenue: own.filter((booking) => booking.status === "COMPLETED").reduce((sum, booking) => sum + booking.price, 0),
          };
        })}
      />
    </div>
  );
}
