"use server";

import { randomBytes } from "node:crypto";
import { revalidatePath } from "next/cache";

import { requireAuth } from "@/lib/auth";
import { db } from "@/lib/db";
import { hashPassword } from "@/lib/password";
import { addTenantAction } from "@/app/actions/tenant";

export type SettingsState = { ok: boolean; error?: string; message?: string };

function touch() {
  revalidatePath("/app/settings");
  revalidatePath("/app/services");
  revalidatePath("/app/team");
  revalidatePath("/app/dashboard");
  revalidatePath("/app/calendar");
}

async function guard(roles: string[] = ["OWNER", "MANAGER"]) {
  const ctx = await requireAuth();
  if (!roles.includes(ctx.role)) return { ctx: null, error: "권한이 없습니다." as string };
  return { ctx, error: null };
}

export async function updateTenantProfileAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };

  const name = String(formData.get("name") ?? "").trim();
  const phone = String(formData.get("phone") ?? "").trim();
  const address = String(formData.get("address") ?? "").trim();
  if (name.length < 2) return { ok: false, error: "매장 이름을 입력해 주세요." };
  if (address.length < 4) return { ok: false, error: "주소를 입력해 주세요." };

  const depositAmount = Number(String(formData.get("depositAmount") ?? "0").replace(/[^\d]/g, "")) || 0;
  const leadTimeHours = Math.min(72, Math.max(0, Number(formData.get("leadTimeHours") ?? 2) || 0));
  const bookingWindowDays = Math.min(120, Math.max(1, Number(formData.get("bookingWindowDays") ?? 30) || 30));
  const slotIntervalMin = [10, 15, 20, 30, 60].includes(Number(formData.get("slotIntervalMin"))) ? Number(formData.get("slotIntervalMin")) : 15;

  await db.tenant.update({
    where: { id: ctx.tenant.id },
    data: {
      name,
      phone,
      address,
      addressDetail: String(formData.get("addressDetail") ?? "").trim() || null,
      tagline: String(formData.get("tagline") ?? "").trim() || null,
      description: String(formData.get("description") ?? "").trim() || null,
      mapUrl: String(formData.get("mapUrl") ?? "").trim() || null,
      parkingInfo: String(formData.get("parkingInfo") ?? "").trim() || null,
      directions: String(formData.get("directions") ?? "").trim() || null,
      prepNotice: String(formData.get("prepNotice") ?? "").trim() || null,
      aftercareNotice: String(formData.get("aftercareNotice") ?? "").trim() || null,
      cancellationPolicy: String(formData.get("cancellationPolicy") ?? "").trim() || null,
      latePolicy: String(formData.get("latePolicy") ?? "").trim() || null,
      depositEnabled: formData.get("depositEnabled") === "on",
      depositAmount,
      leadTimeHours,
      bookingWindowDays,
      slotIntervalMin,
      brandColor: String(formData.get("brandColor") ?? "#4F46E5"),
      assistantName: String(formData.get("assistantName") ?? "리저브").trim() || "리저브",
      assistantTone: String(formData.get("assistantTone") ?? "FRIENDLY"),
      afterHoursMessage: String(formData.get("afterHoursMessage") ?? "").trim() || null,
      handoffPhone: String(formData.get("handoffPhone") ?? "").trim() || null,
    },
  });
  touch();
  return { ok: true, message: "매장 정보를 저장했습니다." };
}

export async function updateBusinessHoursAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };

  for (let weekday = 0; weekday < 7; weekday += 1) {
    const openTime = String(formData.get(`open-${weekday}`) ?? "10:00");
    const closeTime = String(formData.get(`close-${weekday}`) ?? "19:00");
    const breakStart = String(formData.get(`breakStart-${weekday}`) ?? "");
    const breakEnd = String(formData.get(`breakEnd-${weekday}`) ?? "");
    const isClosed = formData.get(`closed-${weekday}`) === "on";
    await db.businessHour.upsert({
      where: { tenantId_weekday: { tenantId: ctx.tenant.id, weekday } },
      create: {
        tenantId: ctx.tenant.id,
        weekday,
        openTime,
        closeTime,
        breakStart: breakStart || null,
        breakEnd: breakEnd || null,
        isClosed,
      },
      update: {
        openTime,
        closeTime,
        breakStart: breakStart || null,
        breakEnd: breakEnd || null,
        isClosed,
      },
    });
  }
  touch();
  revalidatePath("/book", "layout");
  return { ok: true, message: "영업시간을 저장했습니다." };
}

export async function addHolidayAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const date = String(formData.get("date") ?? "");
  const reason = String(formData.get("reason") ?? "임시 휴무").trim() || "임시 휴무";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return { ok: false, error: "날짜를 선택해 주세요." };
  try {
    await db.holiday.create({ data: { tenantId: ctx.tenant.id, date, reason } });
  } catch {
    return { ok: false, error: "이미 등록된 휴무일입니다." };
  }
  touch();
  return { ok: true, message: "휴무일을 추가했습니다." };
}

export async function removeHolidayAction(holidayId: string): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  await db.holiday.deleteMany({ where: { id: holidayId, tenantId: ctx.tenant.id } });
  touch();
  return { ok: true, message: "휴무일을 삭제했습니다." };
}

export async function removeHolidayFormAction(formData: FormData): Promise<void> {
  const holidayId = String(formData.get("holidayId") ?? "");
  if (!holidayId) return;
  await removeHolidayAction(holidayId);
}

export async function createCategoryAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const name = String(formData.get("name") ?? "").trim();
  if (name.length < 1) return { ok: false, error: "카테고리 이름을 입력해 주세요." };
  const count = await db.serviceCategory.count({ where: { tenantId: ctx.tenant.id } });
  await db.serviceCategory.create({ data: { tenantId: ctx.tenant.id, name, sortOrder: count } });
  touch();
  return { ok: true, message: "카테고리를 추가했습니다." };
}

export async function saveServiceAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const id = String(formData.get("id") ?? "");
  const name = String(formData.get("name") ?? "").trim();
  const price = Number(String(formData.get("price") ?? "0").replace(/[^\d]/g, "")) || 0;
  const durationMin = Math.min(600, Math.max(10, Number(formData.get("durationMin") ?? 60) || 60));
  const bufferMin = Math.min(120, Math.max(0, Number(formData.get("bufferMin") ?? 10) || 0));
  const categoryId = String(formData.get("categoryId") ?? "") || null;
  if (name.length < 1) return { ok: false, error: "서비스 이름을 입력해 주세요." };

  const data = {
    name,
    description: String(formData.get("description") ?? "").trim() || null,
    price,
    durationMin,
    bufferMin,
    categoryId,
    depositRequired: formData.get("depositRequired") === "on",
    isActive: formData.get("isActive") !== "off",
    preparation: String(formData.get("preparation") ?? "").trim() || null,
    aftercare: String(formData.get("aftercare") ?? "").trim() || null,
  };

  if (id) {
    const existing = await db.service.findFirst({ where: { id, tenantId: ctx.tenant.id } });
    if (!existing) return { ok: false, error: "서비스를 찾을 수 없습니다." };
    await db.service.update({ where: { id }, data });
  } else {
    const count = await db.service.count({ where: { tenantId: ctx.tenant.id } });
    const created = await db.service.create({ data: { ...data, tenantId: ctx.tenant.id, sortOrder: count } });
    // New services default to every active staff member so the portal stays bookable.
    const staff = await db.staff.findMany({ where: { tenantId: ctx.tenant.id, isActive: true }, select: { id: true } });
    if (staff.length > 0) {
      await db.staffService.createMany({ data: staff.map((member) => ({ staffId: member.id, serviceId: created.id })) });
    }
  }
  touch();
  revalidatePath(`/book/${ctx.tenant.slug}`);
  return { ok: true, message: "서비스를 저장했습니다." };
}

export async function deleteServiceAction(serviceId: string): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const service = await db.service.findFirst({ where: { id: serviceId, tenantId: ctx.tenant.id } });
  if (!service) return { ok: false, error: "서비스를 찾을 수 없습니다." };
  const upcoming = await db.booking.count({
    where: { serviceId, status: { in: ["PENDING", "CONFIRMED"] }, startAt: { gte: new Date() } },
  });
  if (upcoming > 0) {
    await db.service.update({ where: { id: serviceId }, data: { isActive: false } });
    touch();
    return { ok: true, message: `예정된 예약 ${upcoming}건이 있어 판매 중지 처리했습니다.` };
  }
  await db.service.delete({ where: { id: serviceId } });
  touch();
  return { ok: true, message: "서비스를 삭제했습니다." };
}

export async function saveStaffAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const id = String(formData.get("id") ?? "");
  const name = String(formData.get("name") ?? "").trim();
  if (name.length < 1) return { ok: false, error: "담당자 이름을 입력해 주세요." };
  const serviceIds = formData.getAll("serviceIds").map(String);
  const color = String(formData.get("color") ?? "#4F46E5");

  const base = {
    name,
    title: String(formData.get("title") ?? "").trim() || null,
    phone: String(formData.get("phone") ?? "").trim() || null,
    email: String(formData.get("email") ?? "").trim() || null,
    bio: String(formData.get("bio") ?? "").trim() || null,
    color,
    isActive: formData.get("isActive") !== "off",
  };

  let staffId = id;
  if (id) {
    const existing = await db.staff.findFirst({ where: { id, tenantId: ctx.tenant.id } });
    if (!existing) return { ok: false, error: "담당자를 찾을 수 없습니다." };
    await db.staff.update({ where: { id }, data: base });
  } else {
    const count = await db.staff.count({ where: { tenantId: ctx.tenant.id } });
    const created = await db.staff.create({
      data: {
        ...base,
        tenantId: ctx.tenant.id,
        sortOrder: count,
        staffHours: {
          create: [1, 2, 3, 4, 5, 6].map((weekday) => ({ weekday, startTime: "10:00", endTime: weekday === 6 ? "17:00" : "19:00" })),
        },
      },
    });
    staffId = created.id;
  }

  await db.staffService.deleteMany({ where: { staffId } });
  if (serviceIds.length > 0) {
    await db.staffService.createMany({ data: serviceIds.map((serviceId) => ({ staffId, serviceId })) });
  }

  const days = [0, 1, 2, 3, 4, 5, 6];
  for (const weekday of days) {
    const start = String(formData.get(`start-${weekday}`) ?? "");
    const end = String(formData.get(`end-${weekday}`) ?? "");
    if (!start || !end) continue;
    const off = formData.get(`off-${weekday}`) === "on";
    await db.staffHour.upsert({
      where: { staffId_weekday: { staffId, weekday } },
      create: { staffId, weekday, startTime: start, endTime: end, isOff: off },
      update: { startTime: start, endTime: end, isOff: off },
    });
  }

  touch();
  return { ok: true, message: "담당자 정보를 저장했습니다." };
}

export async function toggleStaffAction(staffId: string, isActive: boolean): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  await db.staff.updateMany({ where: { id: staffId, tenantId: ctx.tenant.id }, data: { isActive } });
  touch();
  return { ok: true, message: isActive ? "담당자를 활성화했습니다." : "담당자를 비활성화했습니다." };
}

export async function saveFaqAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const id = String(formData.get("id") ?? "");
  const question = String(formData.get("question") ?? "").trim();
  const answer = String(formData.get("answer") ?? "").trim();
  if (question.length < 3) return { ok: false, error: "질문을 3자 이상 입력해 주세요." };
  if (answer.length < 2) return { ok: false, error: "답변을 입력해 주세요." };

  const data = {
    question,
    answer,
    category: String(formData.get("category") ?? "GENERAL"),
    keywords: String(formData.get("keywords") ?? "").trim(),
    isActive: formData.get("isActive") !== "off",
  };

  if (id) {
    await db.faq.updateMany({ where: { id, tenantId: ctx.tenant.id }, data });
  } else {
    const count = await db.faq.count({ where: { tenantId: ctx.tenant.id } });
    await db.faq.create({ data: { ...data, tenantId: ctx.tenant.id, sortOrder: count } });
  }
  revalidatePath("/app/assistant");
  touch();
  return { ok: true, message: "지식베이스를 저장했습니다." };
}

export async function deleteFaqAction(faqId: string): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  await db.faq.deleteMany({ where: { id: faqId, tenantId: ctx.tenant.id } });
  revalidatePath("/app/assistant");
  touch();
  return { ok: true, message: "FAQ를 삭제했습니다." };
}

export async function saveQuestionAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  const label = String(formData.get("label") ?? "").trim();
  const type = String(formData.get("type") ?? "TEXT");
  const options = String(formData.get("options") ?? "").trim();
  if (label.length < 2) return { ok: false, error: "질문을 입력해 주세요." };
  const count = await db.bookingQuestion.count({ where: { tenantId: ctx.tenant.id } });
  await db.bookingQuestion.create({
    data: { tenantId: ctx.tenant.id, label, type, options: options || null, required: formData.get("required") === "on", sortOrder: count },
  });
  touch();
  return { ok: true, message: "예약 설문 문항을 추가했습니다." };
}

export async function deleteQuestionAction(questionId: string): Promise<SettingsState> {
  const { ctx, error } = await guard();
  if (!ctx) return { ok: false, error };
  await db.bookingQuestion.deleteMany({ where: { id: questionId, tenantId: ctx.tenant.id } });
  touch();
  return { ok: true, message: "문항을 삭제했습니다." };
}

export async function inviteMemberAction(formData: FormData): Promise<SettingsState> {
  const { ctx, error } = await guard(["OWNER"]);
  if (!ctx) return { ok: false, error };
  const email = String(formData.get("email") ?? "").trim().toLowerCase();
  const name = String(formData.get("name") ?? "").trim() || email.split("@")[0];
  const role = String(formData.get("role") ?? "STAFF");
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return { ok: false, error: "이메일을 확인해 주세요." };
  if (!["MANAGER", "STAFF"].includes(role)) return { ok: false, error: "권한을 선택해 주세요." };

  const existingUser = await db.user.findUnique({ where: { email } });
  let userId = existingUser?.id;
  let tempPassword: string | null = null;

  if (!existingUser) {
    tempPassword = randomBytes(6).toString("base64url");
    const created = await db.user.create({ data: { email, name, passwordHash: hashPassword(tempPassword) } });
    userId = created.id;
  }
  if (!userId) return { ok: false, error: "계정을 만들 수 없습니다." };

  const already = await db.membership.findUnique({ where: { userId_tenantId: { userId, tenantId: ctx.tenant.id } } });
  if (already) return { ok: false, error: "이미 이 매장에 소속된 계정입니다." };

  await db.membership.create({ data: { userId, tenantId: ctx.tenant.id, role } });

  const linkedStaff = await db.staff.findFirst({ where: { tenantId: ctx.tenant.id, userId } });
  if (!linkedStaff) {
    const count = await db.staff.count({ where: { tenantId: ctx.tenant.id } });
    await db.staff.create({
      data: {
        tenantId: ctx.tenant.id,
        userId,
        name,
        title: role === "MANAGER" ? "매니저" : "담당자",
        isActive: true,
        sortOrder: count,
        staffHours: {
          create: [1, 2, 3, 4, 5, 6].map((weekday) => ({ weekday, startTime: "10:00", endTime: weekday === 6 ? "17:00" : "19:00" })),
        },
      },
    });
  }

  touch();
  return {
    ok: true,
    message: tempPassword
      ? `${email} 계정을 만들었습니다. 임시 비밀번호: ${tempPassword}`
      : `${existingUser?.name ?? email} 님을 ${role === "MANAGER" ? "매니저" : "담당자"}로 추가했습니다.`,
  };
}

export async function removeMemberAction(membershipId: string): Promise<SettingsState> {
  const { ctx, error } = await guard(["OWNER"]);
  if (!ctx) return { ok: false, error };
  const membership = await db.membership.findFirst({ where: { id: membershipId, tenantId: ctx.tenant.id } });
  if (!membership) return { ok: false, error: "멤버를 찾을 수 없습니다." };
  if (membership.userId === ctx.user.id) return { ok: false, error: "본인 계정은 제거할 수 없습니다." };
  await db.membership.delete({ where: { id: membershipId } });
  touch();
  return { ok: true, message: "멤버를 제거했습니다." };
}

export { addTenantAction };
