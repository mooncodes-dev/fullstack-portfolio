import { db } from "@/lib/db";

export const dynamic = "force-dynamic";

function icsDate(date: Date): string {
  return date.toISOString().replace(/[-:]/g, "").split(".")[0] + "Z";
}

function escapeText(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/\n/g, "\\n").replace(/,/g, "\\,").replace(/;/g, "\\;");
}

export async function GET(_request: Request, { params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  const booking = await db.booking.findUnique({
    where: { code: code.toUpperCase() },
    include: { tenant: true, service: true, staff: true, customer: true },
  });
  if (!booking) return new Response("Not found", { status: 404 });

  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//ReserveFlow AI//Booking//KO",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `UID:${booking.code}@reserveflow.ai`,
    `DTSTAMP:${icsDate(new Date())}`,
    `DTSTART:${icsDate(booking.startAt)}`,
    `DTEND:${icsDate(booking.endAt)}`,
    `SUMMARY:${escapeText(`${booking.tenant.name} · ${booking.service.name}`)}`,
    `DESCRIPTION:${escapeText(`예약번호 ${booking.code}\n담당 ${booking.staff.name}\n${booking.tenant.phone}`)}`,
    `LOCATION:${escapeText(`${booking.tenant.address} ${booking.tenant.addressDetail ?? ""}`)}`,
    "STATUS:CONFIRMED",
    "BEGIN:VALARM",
    "TRIGGER:-PT2H",
    "ACTION:DISPLAY",
    "DESCRIPTION:예약 2시간 전입니다",
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ];

  return new Response(lines.join("\r\n"), {
    headers: {
      "Content-Type": "text/calendar; charset=utf-8",
      "Content-Disposition": `attachment; filename="reserveflow-${booking.code}.ics"`,
    },
  });
}
