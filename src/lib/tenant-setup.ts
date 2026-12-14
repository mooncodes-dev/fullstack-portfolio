import { db } from "@/lib/db";

/** Creates a ready-to-use store: hours, categories, starter services, FAQ, rules. */
export async function bootstrapTenant(input: {
  name: string;
  slug: string;
  businessType: string;
  phone: string;
  address: string;
  ownerUserId: string;
  ownerName: string;
}): Promise<{ tenantId: string; staffId: string }> {
  const preset = PRESETS[input.businessType] ?? PRESETS.BEAUTY;

  const tenant = await db.tenant.create({
    data: {
      slug: input.slug,
      name: input.name,
      businessType: input.businessType,
      phone: input.phone,
      address: input.address,
      tagline: preset.tagline,
      description: preset.description,
      depositEnabled: true,
      depositAmount: 10000,
      cancellationPolicy: "방문 1일 전 오후 6시까지 무료 변경·취소가 가능합니다. 이후에는 예약금이 환불되지 않습니다.",
      latePolicy: "10분 이상 늦으시면 시술이 축소되거나 예약이 취소될 수 있습니다.",
      parkingInfo: "건물 지하 주차장 이용 가능 (2시간 무료)",
      directions: "지하철 2호선 강남역 3번 출구 도보 5분",
      prepNotice: "방문 전 예약 확인 문자를 확인해 주세요.",
      aftercareNotice: "시술 후 24시간 동안은 음주와 사우나를 피해 주세요.",
      afterHoursMessage: "지금은 영업시간 외입니다. 남겨주신 문의는 다음 영업일에 순차적으로 안내드립니다. 예약은 24시간 접수됩니다.",
      businessHours: {
        create: [0, 1, 2, 3, 4, 5, 6].map((weekday) => ({
          weekday,
          openTime: "10:00",
          closeTime: weekday === 6 ? "17:00" : "19:00",
          breakStart: weekday === 0 ? null : "13:00",
          breakEnd: weekday === 0 ? null : "14:00",
          isClosed: weekday === 0,
        })),
      },
      faqs: {
        create: preset.faqs.map((faq, index) => ({ ...faq, sortOrder: index })),
      },
      notificationRules: {
        create: [
          {
            kind: "CONFIRM",
            channel: "ALIMTALK",
            offsetMinutes: 0,
            template:
              "[{{매장명}}] {{고객명}}님, 예약이 확정되었습니다.\n• 서비스: {{서비스}}\n• 일시: {{날짜}} {{시간}}\n• 예약번호: {{예약번호}}",
            enabled: true,
          },
          {
            kind: "D1",
            channel: "ALIMTALK",
            offsetMinutes: 1440,
            template: "[{{매장명}}] 내일 {{시간}}에 {{서비스}} 예약이 있습니다. 예약번호 {{예약번호}}",
            enabled: true,
          },
          {
            kind: "REMINDER",
            channel: "ALIMTALK",
            offsetMinutes: 120,
            template: "[{{매장명}}] {{고객명}}님, {{시간}} 예약이 2시간 남았습니다.",
            enabled: true,
          },
        ],
      },
      bookingQuestions: {
        create: [
          { label: "방문 목적을 알려주세요", type: "TEXT", required: false, sortOrder: 0 },
          { label: "알레르기나 주의할 점이 있나요?", type: "TEXT", required: false, sortOrder: 1 },
        ],
      },
      serviceCategories: { create: [{ name: "기본", sortOrder: 0 }] },
    },
    include: { serviceCategories: true },
  });

  const category = tenant.serviceCategories[0];
  await db.service.createMany({
    data: preset.services.map((service, index) => ({
      tenantId: tenant.id,
      categoryId: category.id,
      name: service.name,
      description: service.description,
      durationMin: service.durationMin,
      bufferMin: 10,
      price: service.price,
      depositRequired: index === 0,
      sortOrder: index,
    })),
  });

  const staff = await db.staff.create({
    data: {
      tenantId: tenant.id,
      userId: input.ownerUserId,
      name: input.ownerName,
      title: "대표",
      color: "#4F46E5",
      sortOrder: 0,
      staffHours: {
        create: [1, 2, 3, 4, 5, 6].map((weekday) => ({ weekday, startTime: "10:00", endTime: weekday === 6 ? "17:00" : "19:00" })),
      },
    },
  });

  const services = await db.service.findMany({ where: { tenantId: tenant.id }, select: { id: true } });
  await db.staffService.createMany({ data: services.map((s) => ({ staffId: staff.id, serviceId: s.id })) });

  await db.membership.create({
    data: { userId: input.ownerUserId, tenantId: tenant.id, role: "OWNER" },
  });

  return { tenantId: tenant.id, staffId: staff.id };
}

export function slugify(input: string): string {
  return input
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 40);
}

const PRESETS: Record<
  string,
  {
    tagline: string;
    description: string;
    services: { name: string; description: string; durationMin: number; price: number }[];
    faqs: { question: string; answer: string; category: string; keywords: string }[];
  }
> = {
  BEAUTY: {
    tagline: "1:1 맞춤 시술로 매일의 컨디션을",
    description: "고객의 모발과 두상에 맞춘 상담부터 시술까지, 담당 디자이너가 책임지고 케어합니다.",
    services: [
      { name: "컷", description: "얼굴형과 모발 상태를 반영한 맞춤 커트", durationMin: 50, price: 35000 },
      { name: "펌", description: "손상 최소화 약제로 자연스러운 볼륨", durationMin: 150, price: 120000 },
      { name: "염색", description: "톤 상담 후 진행하는 컬러 시술", durationMin: 120, price: 95000 },
      { name: "클리닉", description: "모발 손상 케어 집중 트리트먼트", durationMin: 60, price: 60000 },
    ],
    faqs: [
      { question: "주차는 어떻게 하나요?", answer: "건물 지하 주차장을 이용하실 수 있으며 2시간까지 무료입니다. 데스크에서 주차 등록을 도와드립니다.", category: "LOCATION", keywords: "주차,주차장,차,무료 주차" },
      { question: "예약금은 얼마인가요?", answer: "예약 확정을 위해 10,000원의 예약금이 결제되며, 방문 시 시술 금액에서 차감됩니다.", category: "POLICY", keywords: "예약금,금액,결제,차감" },
      { question: "취소하면 예약금이 환불되나요?", answer: "방문 1일 전 오후 6시까지 취소하시면 전액 환불됩니다. 이후 취소는 예약금 환불이 어렵습니다.", category: "POLICY", keywords: "취소,환불,변경,규정" },
      { question: "펌 전에 준비할 것이 있나요?", answer: "시술 2~3일 전부터 컨디셔너 사용을 줄이고, 오시기 전 모발을 감지 않은 상태로 방문해 주세요.", category: "PREP", keywords: "준비,펌 전,샴푸,주의" },
      { question: "시술 후 관리는 어떻게 하나요?", answer: "48시간 동안 샴푸를 미루고, 뜨거운 물과 고데기 사용을 피해 주세요. 전용 홈케어 제품을 안내드립니다.", category: "AFTERCARE", keywords: "시술 후,관리,샴푸,홈케어" },
    ],
  },
  CLINIC: {
    tagline: "정확한 진단, 편안한 진료",
    description: "구강 검진부터 예방 치료까지, 환자 한 분의 시간을 지키는 예약 진료 시스템입니다.",
    services: [
      { name: "스케일링", description: "치석 제거 및 구강 위생 점검", durationMin: 40, price: 50000 },
      { name: "충치 치료", description: "레진·아말감 충전 치료", durationMin: 60, price: 120000 },
      { name: "임플란트 상담", description: "CT 촬영 후 맞춤 치료 계획", durationMin: 30, price: 0 },
      { name: "미백", description: "전문가 미백 1회", durationMin: 60, price: 250000 },
    ],
    faqs: [
      { question: "예약 없이 방문해도 되나요?", answer: "예약 환자 우선 진료로 운영되며, 당일 방문은 대기 시간이 길어질 수 있어 예약을 권장합니다.", category: "GENERAL", keywords: "예약,대기,당일,방문" },
      { question: "보험 적용이 되나요?", answer: "스케일링은 연 1회 건강보험 적용이 가능합니다. 치료 항목별로 적용 여부가 달라 상담 시 안내드립니다.", category: "PRICE", keywords: "보험,적용,급여,스케일링" },
      { question: "주차가 가능한가요?", answer: "건물 지하 2층에 전용 주차 공간이 있으며 진료 시 2시간 무료입니다.", category: "LOCATION", keywords: "주차,주차장,무료" },
      { question: "치료 전 금식해야 하나요?", answer: "일반 진료는 금식이 필요 없습니다. 수면 치료나 발치 전에는 식사 안내를 개별적으로 드립니다.", category: "PREP", keywords: "금식,준비,수면,발치" },
    ],
  },
  STUDIO: {
    tagline: "빛과 공간으로 기록하는 시간",
    description: "촬영 컨셉 상담부터 보정본 전달까지, 예약과 촬영 진행 상황을 한 번에 관리합니다.",
    services: [
      { name: "프로필 촬영", description: "보정본 5장 포함 1시간 촬영", durationMin: 60, price: 150000 },
      { name: "가족사진", description: "2~4인 가족 촬영, 보정본 10장", durationMin: 90, price: 250000 },
      { name: "커플 촬영", description: "야외 촬영 포함 2시간", durationMin: 120, price: 300000 },
    ],
    faqs: [
      { question: "촬영 후 사진은 언제 받을 수 있나요?", answer: "촬영 후 7영업일 이내에 보정본을 온라인 갤러리로 전달드립니다.", category: "GENERAL", keywords: "사진,전달,보정,기간" },
      { question: "주차 공간이 있나요?", answer: "스튜디오 앞 주차 2대까지 가능하며, 추가 차량은 인근 공영주차장을 이용해 주세요.", category: "LOCATION", keywords: "주차,차량,공영주차장" },
    ],
  },
  ACADEMY: {
    tagline: "성적이 오르는 수업 설계",
    description: "학습 진단 후 반 편성까지, 상담 예약과 수업 관리가 하나로 이어집니다.",
    services: [
      { name: "입학 상담", description: "학습 수준 진단 및 반 배정 상담", durationMin: 40, price: 0 },
      { name: "내신 대비반", description: "주 2회 · 월 8회 수업", durationMin: 90, price: 320000 },
      { name: "1:1 클리닉", description: "개별 약점 보완 수업", durationMin: 60, price: 80000 },
    ],
    faqs: [
      { question: "수강료 환불 규정은 어떻게 되나요?", answer: "학원법 기준에 따라 수강 시작 후 경과 일수와 학습한 회차에 따라 환불됩니다.", category: "POLICY", keywords: "환불,수강료,규정,학원법" },
      { question: "체험 수업이 가능한가요?", answer: "입학 상담 후 진단 테스트와 1회 체험 수업을 무료로 제공합니다.", category: "GENERAL", keywords: "체험,무료,테스트" },
    ],
  },
  FITNESS: {
    tagline: "내 몸에 맞춘 운동 설계",
    description: "체형 분석과 목표 설정 후 1:1로 진행되는 트레이닝 세션을 예약제로 운영합니다.",
    services: [
      { name: "PT 체험", description: "체형 분석 + 1회 트레이닝", durationMin: 60, price: 30000 },
      { name: "PT 10회권", description: "1:1 퍼스널 트레이닝", durationMin: 60, price: 700000 },
      { name: "자세 교정", description: "자세 분석 후 교정 운동", durationMin: 50, price: 80000 },
    ],
    faqs: [
      { question: "샤워실이 있나요?", answer: "체육관 내 남녀 샤워실과 탈의실이 구비되어 있으며 수건은 무료로 제공됩니다.", category: "GENERAL", keywords: "샤워,탈의실,수건" },
      { question: "주차는 어떻게 하나요?", answer: "건물 지하 주차 2시간 무료이며, 차량 번호를 데스크에 알려 주세요.", category: "LOCATION", keywords: "주차,차량,무료" },
    ],
  },
};

export function slugOrFallback(input: string, fallback: string): string {
  const slug = slugify(input);
  return slug.length >= 3 ? slug : fallback;
}
