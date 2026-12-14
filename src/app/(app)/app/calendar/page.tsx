import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { addDaysKey, kstInstant, monthKeys, parseDateKey, startOfWeekKey, todayKey, weekKeys } from "@/lib/time";
import { CalendarBoard, type CalendarBooking, type CalendarStaff, type CalendarService } from "@/components/calendar/calendar-board";

export const metadata = { title: "스마트 캘린더" };

type View = "day" | "week" | "month";

function rangeFor(view: View, date: string): { start: string; end: string; days: string[] } {
  if (view === "week") {
    const days = weekKeys(date);
    return { start: days[0], end: days[6], days };
  }
  if (view === "month") {
    const { year, month } = parseDateKey(date);
    const first = `${year}-${String(month).padStart(2, "0")}-01`;
    const start = startOfWeekKey(first);
    const days = Array.from({ length: 42 }, (_, i) => addDaysKey(start, i));
    return { start: days[0], end: days[41], days };
  }
  return { start: date, end: date, days: [date] };
}

export default async function CalendarPage({
  searchParams,
}: {
  searchParams: Promise<{ date?: string; view?: string; staff?: string; new?: string }>;
}) {
  const params = await searchParams;
  const ctx = await requireAuth();
  const tenantId = ctx.tenant.id;
  const view: View = params.view === "week" || params.view === "month" ? params.view : "day";
  const date = /^\d{4}-\d{2}-\d{2}$/.test(params.date ?? "") ? (params.date as string) : todayKey();
  const { start, end, days } = rangeFor(view, date);

  const [staff, services, bookings, hours, holidays, customers] = await Promise.all([
    db.staff.findMany({ where: { tenantId, isActive: true }, orderBy: [{ sortOrder: "asc" }, { createdAt: "asc" }] }),
    db.service.findMany({
      where: { tenantId, isActive: true },
      include: { category: true },
      orderBy: [{ sortOrder: "asc" }, { name: "asc" }],
    }),
    db.booking.findMany({
      where: { tenantId, startAt: { gte: kstInstant(start), lt: kstInstant(addDaysKey(end, 1)) } },
      include: {
        customer: { select: { id: true, name: true, phone: true, tags: true } },
        service: { select: { id: true, name: true, durationMin: true } },
        staff: { select: { id: true, name: true, color: true } },
      },
      orderBy: { startAt: "asc" },
    }),
    db.businessHour.findMany({ where: { tenantId } }),
    db.holiday.findMany({ where: { tenantId, date: { gte: start, lte: end } } }),
    db.customer.findMany({
      where: { tenantId },
      select: { id: true, name: true, phone: true },
      orderBy: { lastVisitAt: "desc" },
      take: 400,
    }),
  ]);

  const serialized: CalendarBooking[] = bookings.map((booking) => ({
    id: booking.id,
    code: booking.code,
    startAt: booking.startAt.toISOString(),
    endAt: booking.endAt.toISOString(),
    status: booking.status,
    price: booking.price,
    channel: booking.channel,
    customerId: booking.customer.id,
    customerName: booking.customer.name,
    customerPhone: booking.customer.phone,
    customerTags: booking.customer.tags,
    serviceId: booking.service.id,
    serviceName: booking.service.name,
    durationMin: booking.service.durationMin,
    staffId: booking.staff.id,
    staffName: booking.staff.name,
    staffColor: booking.staff.color,
    requestNote: booking.requestNote,
    depositAmount: booking.depositAmount,
    paymentStatus: booking.paymentStatus,
  }));

  const staffData: CalendarStaff[] = staff.map((member) => ({
    id: member.id,
    name: member.name,
    color: member.color,
    title: member.title,
  }));

  const serviceData: CalendarService[] = services.map((service) => ({
    id: service.id,
    name: service.name,
    price: service.price,
    durationMin: service.durationMin,
    category: service.category?.name ?? "기본",
  }));

  return (
    <CalendarBoard
      view={view}
      date={date}
      days={days}
      bookings={serialized}
      staff={staffData}
      services={serviceData}
      hours={hours.map((row) => ({ weekday: row.weekday, openTime: row.openTime, closeTime: row.closeTime, isClosed: row.isClosed }))}
      holidays={holidays.map((row) => ({ date: row.date, reason: row.reason }))}
      customers={customers}
      staffFilter={params.staff ?? "all"}
      autoOpenNew={params.new === "1"}
      tenantSlug={ctx.tenant.slug}
    />
  );
}
