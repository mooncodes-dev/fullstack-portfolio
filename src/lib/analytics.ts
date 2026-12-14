import { db } from "@/lib/db";
import { addDaysKey, kstInstant, todayKey } from "@/lib/time";

export type RangeDays = 7 | 30 | 90;

export type Analytics = {
  range: { days: number; startDate: string; endDate: string };
  revenue: number;
  revenuePrev: number;
  completed: number;
  bookings: number;
  cancelled: number;
  noShow: number;
  noShowRate: number;
  cancelRate: number;
  avgTicket: number;
  newCustomers: number;
  revisitRate: number;
  conversionRate: number;
  depositCollected: number;
  series: { date: string; revenue: number; bookings: number; completed: number }[];
  topServices: { id: string; name: string; count: number; revenue: number }[];
  staffStats: { id: string; name: string; color: string; count: number; revenue: number; noShow: number }[];
  channelMix: { channel: string; count: number }[];
  peakHours: { hour: number; count: number }[];
  weekdayMix: { weekday: number; count: number; revenue: number }[];
  stageCounts: Record<string, number>;
};

function hourOf(date: Date): number {
  return new Date(date.getTime() + 9 * 3600_000).getUTCHours();
}

function weekdayOf(date: Date): number {
  return new Date(date.getTime() + 9 * 3600_000).getUTCDay();
}

export async function getAnalytics(tenantId: string, days: RangeDays = 30): Promise<Analytics> {
  const endDate = todayKey();
  const startDate = addDaysKey(endDate, -(days - 1));
  const prevStart = addDaysKey(startDate, -days);
  const rangeStart = kstInstant(startDate);
  const rangeEnd = kstInstant(addDaysKey(endDate, 1));
  const prevStartInstant = kstInstant(prevStart);

  const [bookings, prevBookings, customers, leads] = await Promise.all([
    db.booking.findMany({
      where: { tenantId, startAt: { gte: rangeStart, lt: rangeEnd } },
      include: { service: { select: { id: true, name: true } }, staff: { select: { id: true, name: true, color: true } } },
    }),
    db.booking.findMany({
      where: { tenantId, startAt: { gte: prevStartInstant, lt: rangeStart } },
      select: { price: true, status: true },
    }),
    db.customer.findMany({
      where: { tenantId, createdAt: { gte: rangeStart, lt: rangeEnd } },
      select: { id: true },
    }),
    db.lead.findMany({
      where: { tenantId, createdAt: { gte: rangeStart, lt: rangeEnd } },
      select: { stage: true },
    }),
  ]);

  const completedBookings = bookings.filter((b) => b.status === "COMPLETED");
  const revenue = completedBookings.reduce((sum, b) => sum + b.price, 0);
  const revenuePrev = prevBookings.filter((b) => b.status === "COMPLETED").reduce((sum, b) => sum + b.price, 0);
  const noShow = bookings.filter((b) => b.status === "NO_SHOW").length;
  const cancelled = bookings.filter((b) => b.status === "CANCELLED").length;
  const counted = bookings.filter((b) => b.status !== "PENDING").length;

  const byDate = new Map<string, { revenue: number; bookings: number; completed: number }>();
  for (let i = 0; i < days; i += 1) {
    byDate.set(addDaysKey(startDate, i), { revenue: 0, bookings: 0, completed: 0 });
  }
  for (const booking of bookings) {
    const key = new Date(booking.startAt.getTime() + 9 * 3600_000).toISOString().slice(0, 10);
    const entry = byDate.get(key);
    if (!entry) continue;
    entry.bookings += 1;
    if (booking.status === "COMPLETED") {
      entry.completed += 1;
      entry.revenue += booking.price;
    }
  }

  const serviceMap = new Map<string, { id: string; name: string; count: number; revenue: number }>();
  for (const booking of completedBookings) {
    const entry = serviceMap.get(booking.service.id) ?? { id: booking.service.id, name: booking.service.name, count: 0, revenue: 0 };
    entry.count += 1;
    entry.revenue += booking.price;
    serviceMap.set(booking.service.id, entry);
  }

  const staffMap = new Map<string, { id: string; name: string; color: string; count: number; revenue: number; noShow: number }>();
  for (const booking of bookings) {
    if (booking.status === "CANCELLED") continue;
    const entry = staffMap.get(booking.staff.id) ?? {
      id: booking.staff.id,
      name: booking.staff.name,
      color: booking.staff.color,
      count: 0,
      revenue: 0,
      noShow: 0,
    };
    entry.count += 1;
    if (booking.status === "COMPLETED") entry.revenue += booking.price;
    if (booking.status === "NO_SHOW") entry.noShow += 1;
    staffMap.set(booking.staff.id, entry);
  }

  const channelMap = new Map<string, number>();
  const hourMap = new Map<number, number>();
  const weekdayMap = new Map<number, { count: number; revenue: number }>();
  for (const booking of bookings) {
    channelMap.set(booking.channel, (channelMap.get(booking.channel) ?? 0) + 1);
    const hour = hourOf(booking.startAt);
    hourMap.set(hour, (hourMap.get(hour) ?? 0) + 1);
    const wd = weekdayOf(booking.startAt);
    const wdEntry = weekdayMap.get(wd) ?? { count: 0, revenue: 0 };
    wdEntry.count += 1;
    if (booking.status === "COMPLETED") wdEntry.revenue += booking.price;
    weekdayMap.set(wd, wdEntry);
  }

  const stageCounts: Record<string, number> = { NEW: 0, CONFIRMED: 0, VISITED: 0, CHURNED: 0, CARE: 0 };
  const allStages = await db.lead.groupBy({ by: ["stage"], where: { tenantId }, _count: { _all: true } });
  for (const row of allStages) stageCounts[row.stage] = row._count._all;

  const convertedLeads = leads.filter((l) => l.stage !== "NEW").length;
  const repeatCustomers = new Set(completedBookings.map((b) => b.customerId)).size;

  const deposits = await db.payment.aggregate({
    where: { tenantId, paidAt: { gte: rangeStart, lt: rangeEnd }, status: "PAID" },
    _sum: { amount: true },
  });

  // A customer is "revisiting" when they had 2+ completed visits in the range.
  const visitCounts = new Map<string, number>();
  for (const booking of completedBookings) {
    visitCounts.set(booking.customerId, (visitCounts.get(booking.customerId) ?? 0) + 1);
  }
  const returning = [...visitCounts.values()].filter((c) => c >= 2).length;

  return {
    range: { days, startDate, endDate },
    revenue,
    revenuePrev,
    completed: completedBookings.length,
    bookings: bookings.length,
    cancelled,
    noShow,
    noShowRate: counted ? (noShow / counted) * 100 : 0,
    cancelRate: counted ? (cancelled / counted) * 100 : 0,
    avgTicket: completedBookings.length ? Math.round(revenue / completedBookings.length) : 0,
    newCustomers: customers.length,
    revisitRate: repeatCustomers ? (returning / repeatCustomers) * 100 : 0,
    conversionRate: leads.length ? (convertedLeads / leads.length) * 100 : 0,
    depositCollected: deposits._sum.amount ?? 0,
    series: [...byDate.entries()].map(([date, value]) => ({ date, ...value })),
    topServices: [...serviceMap.values()].sort((a, b) => b.revenue - a.revenue).slice(0, 6),
    staffStats: [...staffMap.values()].sort((a, b) => b.revenue - a.revenue),
    channelMix: [...channelMap.entries()].map(([channel, count]) => ({ channel, count })).sort((a, b) => b.count - a.count),
    peakHours: Array.from({ length: 15 }, (_, i) => ({ hour: i + 8, count: hourMap.get(i + 8) ?? 0 })),
    weekdayMix: [1, 2, 3, 4, 5, 6, 0].map((weekday) => ({
      weekday,
      count: weekdayMap.get(weekday)?.count ?? 0,
      revenue: weekdayMap.get(weekday)?.revenue ?? 0,
    })),
    stageCounts,
  };
}

export async function getDashboardStats(tenantId: string) {
  const today = todayKey();
  const dayStart = kstInstant(today);
  const dayEnd = kstInstant(addDaysKey(today, 1));
  const weekStart = kstInstant(addDaysKey(today, -6));

  const [todayBookings, weekBookings, pendingLeads, openTickets, conversations, unread] = await Promise.all([
    db.booking.findMany({
      where: { tenantId, startAt: { gte: dayStart, lt: dayEnd } },
      include: { customer: true, service: true, staff: true },
      orderBy: { startAt: "asc" },
    }),
    db.booking.findMany({
      where: { tenantId, startAt: { gte: weekStart, lt: dayEnd } },
      select: { price: true, status: true, startAt: true },
    }),
    db.lead.findMany({ where: { tenantId }, select: { stage: true, value: true } }),
    db.supportTicket.count({ where: { tenantId, status: "OPEN" } }),
    db.conversation.count({ where: { tenantId, lastMessageAt: { gte: dayStart } } }),
    db.conversation.count({ where: { tenantId, status: "HANDOFF" } }),
  ]);

  const weekRevenue = weekBookings.filter((b) => b.status === "COMPLETED").reduce((sum, b) => sum + b.price, 0);
  const todayRevenue = todayBookings.filter((b) => b.status === "COMPLETED").reduce((sum, b) => sum + b.price, 0);
  const todayConfirmed = todayBookings.filter((b) => b.status === "CONFIRMED" || b.status === "COMPLETED").length;
  const todayNoShowRisk = todayBookings.filter((b) => b.status === "PENDING").length;

  return {
    today,
    todayBookings,
    todayRevenue,
    todayConfirmed,
    todayNoShowRisk,
    weekRevenue,
    weekBookings: weekBookings.length,
    pendingLeads: pendingLeads.filter((l) => l.stage === "NEW").length,
    careLeads: pendingLeads.filter((l) => l.stage === "CARE").length,
    pipelineValue: pendingLeads.reduce((sum, l) => sum + l.value, 0),
    openTickets,
    conversationsToday: conversations,
    handoffConversations: unread,
  };
}

/** Customers whose revisit cycle has passed — used by the CRM care column and dashboard. */
export async function getCareDueCustomers(tenantId: string, limit = 8) {
  const cutoff = new Date(Date.now() - 21 * 24 * 3600_000);
  return db.customer.findMany({
    where: { tenantId, lastVisitAt: { lt: cutoff }, visitCount: { gte: 1 } },
    orderBy: { lastVisitAt: "asc" },
    take: limit,
    select: { id: true, name: true, phone: true, lastVisitAt: true, visitCount: true, totalSpent: true, tags: true },
  });
}
