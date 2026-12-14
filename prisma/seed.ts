/**
 * ReserveFlow AI demo seed.
 *
 * Creates three realistic stores (beauty / dental / academy) with staff,
 * services, FAQ knowledge bases, 75 days of history plus three weeks of future
 * bookings, a live CRM pipeline, AI conversation logs and reminder logs.
 *
 * Run: npm run db:seed   (or npm run db:reset to rebuild from scratch)
 */

import { PrismaClient } from "@prisma/client";

import { hashPassword } from "../src/lib/password";

const db = new PrismaClient();

const KST = 9 * 3600_000;
const DAY = 86_400_000;

function pad(n: number): string {
  return String(n).padStart(2, "0");
}

function keyOf(date: Date): string {
  const shifted = new Date(date.getTime() + KST);
  return `${shifted.getUTCFullYear()}-${pad(shifted.getUTCMonth() + 1)}-${pad(shifted.getUTCDate())}`;
}

function instant(key: string, time: string): Date {
  const [y, m, d] = key.split("-").map(Number);
  const [hh, mm] = time.split(":").map(Number);
  return new Date(Date.UTC(y, m - 1, d, hh, mm) - KST);
}

function addDays(key: string, days: number): string {
  const [y, m, d] = key.split("-").map(Number);
  const next = new Date(Date.UTC(y, m - 1, d) + days * DAY);
  return `${next.getUTCFullYear()}-${pad(next.getUTCMonth() + 1)}-${pad(next.getUTCDate())}`;
}

function weekdayOf(key: string): number {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}

function minutes(time: string): number {
  const [h, m] = time.split(":").map(Number);
  return h * 60 + m;
}

function hhmm(value: number): string {
  return `${pad(Math.floor(value / 60))}:${pad(value % 60)}`;
}

/** Deterministic PRNG so every seed run produces the same screenshots. */
function mulberry32(seed: number) {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const rand = mulberry32(20261214);
const pick = <T,>(list: T[]): T => list[Math.floor(rand() * list.length)];
const chance = (probability: number): boolean => rand() < probability;
const int = (min: number, max: number): number => Math.floor(rand() * (max - min + 1)) + min;

const SURNAMES = ["김", "이", "박", "최", "정", "강", "조", "윤", "장", "임", "한", "오", "서", "신", "권", "황", "안", "송", "류", "홍"];
const GIVEN = ["서연", "도윤", "지우", "하준", "지민", "예준", "수아", "현우", "지아", "민서", "윤서", "지훈", "서윤", "채원", "다은", "유진", "하늘", "지원", "소율", "건우", "예린", "시우", "나윤", "태희", "은채", "준서", "다인", "연우", "가은", "정우", "혜원", "승민", "미르", "보라", "석현", "아린"];

const MALE = new Set(["도윤", "하준", "예준", "현우", "지훈", "건우", "시우", "준서", "연우", "정우", "승민", "석현"]);

function personName(): string {
  return `${pick(SURNAMES)}${pick(GIVEN)}`;
}

function phone(used: Set<string>, index: number): string {
  const base = 3100 + index;
  const number = `010-${String(base).padStart(4, "0")}-${String(int(1000, 9999)).padStart(4, "0")}`;
  if (used.has(number)) return phone(used, index + 1);
  used.add(number);
  return number;
}

function code(): string {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  return `RF-${Array.from({ length: 6 }, () => alphabet[int(0, alphabet.length - 1)]).join("")}`;
}

type StaffSeed = { name: string; title: string; color: string; services: number[] };

type TenantSeed = {
  slug: string;
  name: string;
  businessType: string;
  tagline: string;
  description: string;
  phone: string;
  address: string;
  addressDetail?: string;
  parkingInfo: string;
  directions: string;
  prepNotice: string;
  aftercareNotice: string;
  color: string;
  depositAmount: number;
  hours: { weekday: number; open: string; close: string; breakStart?: string; breakEnd?: string; closed?: boolean }[];
  categories: { name: string; services: { name: string; description: string; duration: number; price: number; deposit?: boolean }[] }[];
  staff: StaffSeed[];
  faqs: { question: string; answer: string; category: string; keywords: string }[];
  questions: { label: string; type: string; options?: string; required: boolean }[];
  customers: number;
  perDay: [number, number];
  holidays: { offset: number; reason: string }[];
};

const TENANTS: TenantSeed[] = [
  {
    slug: "salon-muse",
    name: "살롱 뮤즈 방배점",
    businessType: "BEAUTY",
    tagline: "1:1 맞춤 시술로 매일의 컨디션을",
    description:
      "방배역 5번 출구 도보 3분, 4명의 디자이너가 모발 상태와 두상에 맞춘 시술을 제안합니다. 상담부터 홈케어 안내까지 책임지고 케어합니다.",
    phone: "02-595-2841",
    address: "서울 서초구 방배로 187",
    addressDetail: "2층 201호",
    parkingInfo: "건물 지하 주차장 2시간 무료 (데스크에서 등록)",
    directions: "지하철 7호선 내방역 5번 출구 도보 3분, 방배경찰서 뒤편",
    prepNotice: "펌·염색은 시술 2~3일 전부터 컨디셔너 사용을 줄여 주세요. 오시기 전 샴푸는 하지 않아도 됩니다.",
    aftercareNotice: "시술 후 48시간은 샴푸·사우나·고데기 사용을 피해 주세요.",
    color: "#4F46E5",
    depositAmount: 10000,
    hours: [
      { weekday: 0, open: "10:00", close: "17:00", closed: true },
      { weekday: 1, open: "10:00", close: "20:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 2, open: "10:00", close: "20:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 3, open: "10:00", close: "20:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 4, open: "10:00", close: "21:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 5, open: "10:00", close: "21:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 6, open: "10:00", close: "18:00" },
    ],
    categories: [
      {
        name: "컷",
        services: [
          { name: "시그니처 컷", description: "얼굴형·모발 흐름 분석 후 진행하는 1:1 커트", duration: 50, price: 38000, deposit: true },
          { name: "앞머리 정리", description: "앞머리·옆머리 라인 정리", duration: 20, price: 12000 },
          { name: "남성 컷", description: "남성 맞춤 커트와 스타일링", duration: 40, price: 28000 },
        ],
      },
      {
        name: "펌 · 컬러",
        services: [
          { name: "볼륨 매직", description: "손상 최소화 약제로 자연스러운 볼륨", duration: 150, price: 145000, deposit: true },
          { name: "레이어드 컬", description: "결 방향을 살린 레이어드 펌", duration: 130, price: 128000, deposit: true },
          { name: "톤다운 염색", description: "피부톤에 맞춘 맞춤 컬러", duration: 120, price: 99000, deposit: true },
          { name: "뿌리 염색", description: "새치 커버 부분 염색", duration: 60, price: 55000 },
        ],
      },
      {
        name: "클리닉",
        services: [
          { name: "실크 클리닉", description: "모발 단백질 집중 케어", duration: 50, price: 65000 },
          { name: "두피 스케일링", description: "두피 각질·유분 정리", duration: 30, price: 35000 },
        ],
      },
    ],
    staff: [
      { name: "정지은", title: "원장 · 디자이너", color: "#4F46E5", services: [0, 1, 2, 3, 4, 5, 6, 7, 8] },
      { name: "김하늘", title: "실장 · 디자이너", color: "#0EA5E9", services: [0, 1, 2, 3, 4, 6, 7, 8] },
      { name: "이서윤", title: "디자이너", color: "#10B981", services: [0, 2, 3, 5, 6, 7] },
      { name: "박준영", title: "디자이너", color: "#F59E0B", services: [0, 2, 5, 7, 8] },
    ],
    faqs: [
      { question: "주차는 어떻게 하나요?", answer: "건물 지하 주차장을 이용하실 수 있고 2시간까지 무료입니다. 오실 때 차량 번호를 말씀해 주시면 데스크에서 등록해 드립니다.", category: "LOCATION", keywords: "주차,주차장,차,무료 주차,발렛" },
      { question: "예약금은 얼마이고 환불되나요?", answer: "예약 확정을 위해 10,000원의 예약금이 결제되며, 방문 시 시술 금액에서 차감됩니다. 방문 1일 전 오후 6시까지 취소하면 전액 환불됩니다.", category: "POLICY", keywords: "예약금,환불,취소,차감,금액" },
      { question: "펌 전에 준비할 것이 있나요?", answer: "시술 2~3일 전부터 컨디셔너와 트리트먼트 사용을 줄여 주세요. 두피가 예민하시면 상담 시 미리 말씀해 주세요.", category: "PREP", keywords: "준비,펌 전,샴푸,주의사항" },
      { question: "염색 후 관리는 어떻게 하나요?", answer: "48시간 동안은 샴푸를 미루고, 뜨거운 물과 고데기 사용을 피해 주세요. 컬러 유지 샴푸를 추천해 드립니다.", category: "AFTERCARE", keywords: "시술 후,관리,염색 후,샴푸,색빠짐" },
      { question: "당일 예약도 가능한가요?", answer: "당일은 취소 자리가 날 때만 가능합니다. 예약 페이지에서 실시간 잔여 시간을 확인하시면 가장 정확합니다.", category: "GENERAL", keywords: "당일,오늘,예약,가능" },
      { question: "디자이너를 지정할 수 있나요?", answer: "네, 예약 2단계에서 원하시는 디자이너를 선택하실 수 있습니다. 처음이시면 빠른 예약을 추천드려요.", category: "GENERAL", keywords: "디자이너,지정,담당자,실장" },
      { question: "시술 시간은 얼마나 걸리나요?", answer: "컷은 약 50분, 펌은 2시간 30분, 염색은 2시간 정도 소요됩니다. 모발 상태에 따라 20~30분 차이가 날 수 있어요.", category: "GENERAL", keywords: "시간,소요,얼마나,걸려" },
    ],
    questions: [
      { label: "알레르기나 두피 민감도가 있나요?", type: "TEXT", required: false },
      { label: "원하는 스타일을 알려주세요", type: "TEXT", required: false },
    ],
    customers: 64,
    perDay: [3, 7],
    holidays: [{ offset: 12, reason: "매장 정기 소독 휴무" }],
  },
  {
    slug: "barun-dental",
    name: "바른치과의원",
    businessType: "CLINIC",
    tagline: "정확한 진단, 편안한 진료",
    description:
      "구강 검진부터 예방 치료, 미백까지. 예약 시간을 지키는 진료 시스템으로 대기 없이 진료받으실 수 있습니다.",
    phone: "02-3472-7720",
    address: "서울 서초구 서초대로 274",
    addressDetail: "5층",
    parkingInfo: "건물 지하 2층 전용 주차 (진료 시 2시간 무료)",
    directions: "지하철 2호선 강남역 3번 출구 도보 6분, 서초세무서 맞은편",
    prepNotice: "수면 치료나 발치 전에는 식사 안내를 개별적으로 드립니다. 일반 진료는 금식이 필요 없습니다.",
    aftercareNotice: "치료 후 24시간은 뜨겁고 자극적인 음식과 음주를 피해 주세요.",
    color: "#0EA5E9",
    depositAmount: 20000,
    hours: [
      { weekday: 0, open: "10:00", close: "14:00", closed: true },
      { weekday: 1, open: "09:30", close: "19:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 2, open: "09:30", close: "19:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 3, open: "09:30", close: "19:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 4, open: "09:30", close: "20:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 5, open: "09:30", close: "18:00", breakStart: "13:00", breakEnd: "14:00" },
      { weekday: 6, open: "10:00", close: "14:00" },
    ],
    categories: [
      {
        name: "검진 · 예방",
        services: [
          { name: "스케일링", description: "치석 제거 및 구강 위생 점검 (연 1회 보험 적용)", duration: 40, price: 50000, deposit: true },
          { name: "정기 검진", description: "구강 검진과 X-ray 촬영", duration: 30, price: 0 },
          { name: "불소 도포", description: "충치 예방 불소 코팅", duration: 20, price: 20000 },
        ],
      },
      {
        name: "치료",
        services: [
          { name: "충치 치료 (레진)", description: "레진 충전 치료, 1~2회", duration: 50, price: 130000, deposit: true },
          { name: "신경 치료", description: "근관 치료, 내원 2~3회", duration: 70, price: 250000, deposit: true },
          { name: "사랑니 발치", description: "파노라마 촬영 후 발치", duration: 60, price: 180000, deposit: true },
        ],
      },
      {
        name: "심미 · 교정",
        services: [
          { name: "전문가 미백", description: "1회 미백 + 홈케어 키트", duration: 60, price: 260000 },
          { name: "교정 상담", description: "교정 진단 및 치료 계획 (비용은 상담 시 안내)", duration: 40, price: 0 },
        ],
      },
    ],
    staff: [
      { name: "윤태호", title: "대표원장", color: "#0EA5E9", services: [0, 1, 2, 3, 4, 5, 6, 7] },
      { name: "한지민", title: "원장 (교정)", color: "#4F46E5", services: [0, 1, 2, 6, 7] },
      { name: "김보라", title: "위생사", color: "#10B981", services: [0, 1, 2] },
    ],
    faqs: [
      { question: "보험 적용이 되나요?", answer: "스케일링은 연 1회 건강보험 적용이 가능합니다. 충치 치료·신경 치료는 항목별로 적용 여부가 달라 진료 후 안내드립니다.", category: "PRICE", keywords: "보험,급여,적용,스케일링,건강보험" },
      { question: "예약 없이 방문해도 되나요?", answer: "예약 환자 우선 진료로 운영되고 있어, 예약 없이 방문하시면 대기 시간이 길어질 수 있습니다.", category: "GENERAL", keywords: "예약,대기,당일,방문" },
      { question: "주차 공간이 있나요?", answer: "건물 지하 2층에 전용 주차 공간이 있으며 진료 시 2시간 무료입니다. 차량 번호를 접수처에 알려 주세요.", category: "LOCATION", keywords: "주차,주차장,차량,무료" },
      { question: "치료 전에 금식해야 하나요?", answer: "일반 진료는 금식이 필요 없습니다. 수면 치료나 발치 전에는 식사 안내를 별도로 드립니다.", category: "PREP", keywords: "금식,준비,수면,발치" },
      { question: "치료 후 주의사항이 있나요?", answer: "24시간 동안 뜨겁고 자극적인 음식과 음주를 피해 주세요. 발치 후에는 빨대 사용도 삼가 주세요.", category: "AFTERCARE", keywords: "치료 후,주의,회복,음주" },
      { question: "미백은 얼마나 지속되나요?", answer: "평균 6개월~1년이며, 커피·흡연·와인 섭취에 따라 차이가 있습니다. 6개월 후 터치업을 권장합니다.", category: "PRICE", keywords: "미백,지속,기간,비용" },
    ],
    questions: [
      { label: "치과 방문 목적을 알려주세요", type: "SELECT", options: JSON.stringify(["검진", "충치 치료", "미백", "교정 상담", "기타"]), required: true },
      { label: "복용 중인 약이 있나요?", type: "TEXT", required: false },
    ],
    customers: 52,
    perDay: [3, 6],
    holidays: [{ offset: 9, reason: "치과의사 협회 세미나" }],
  },
  {
    slug: "grace-academy",
    name: "그레이스 영어학원",
    businessType: "ACADEMY",
    tagline: "성적이 오르는 수업 설계",
    description:
      "학습 진단부터 반 배정, 내신 대비까지. 상담 예약과 수업 관리가 하나로 이어지는 교습소입니다.",
    phone: "02-522-1188",
    address: "서울 서초구 동작대로 112",
    addressDetail: "3층",
    parkingInfo: "학원 앞 주차 2대 가능 (30분 무료)",
    directions: "지하철 7호선 내방역 2번 출구 도보 5분",
    prepNotice: "상담 시 학생의 최근 시험 성적표나 문제집을 지참하시면 진단이 빠릅니다.",
    aftercareNotice: "수업 결석 시 보강은 1주 이내에 별도 예약해 주세요.",
    color: "#8B5CF6",
    depositAmount: 30000,
    hours: [
      { weekday: 0, open: "10:00", close: "16:00", closed: true },
      { weekday: 1, open: "14:00", close: "22:00" },
      { weekday: 2, open: "14:00", close: "22:00" },
      { weekday: 3, open: "14:00", close: "22:00" },
      { weekday: 4, open: "14:00", close: "22:00" },
      { weekday: 5, open: "14:00", close: "21:00" },
      { weekday: 6, open: "10:00", close: "16:00" },
    ],
    categories: [
      {
        name: "상담 · 진단",
        services: [
          { name: "입학 상담", description: "학습 수준 진단 후 반 배정 상담", duration: 40, price: 0, deposit: true },
          { name: "진단 테스트", description: "영어 수준 테스트 + 결과 해설", duration: 60, price: 20000 },
        ],
      },
      {
        name: "수업",
        services: [
          { name: "내신 대비반", description: "주 2회 · 월 8회 수업", duration: 90, price: 320000 },
          { name: "1:1 클리닉", description: "개인 약점 보완 집중 수업", duration: 60, price: 80000 },
          { name: "수능 대비반", description: "주 2회 · 월 8회 수업", duration: 120, price: 380000 },
        ],
      },
    ],
    staff: [
      { name: "그레이스 박", title: "원장", color: "#8B5CF6", services: [0, 1, 2, 3, 4] },
      { name: "최서현", title: "영어 강사", color: "#10B981", services: [1, 2, 3, 4] },
      { name: "이도현", title: "영어 강사", color: "#F59E0B", services: [2, 3, 4] },
    ],
    faqs: [
      { question: "수강료 환불 규정은 어떻게 되나요?", answer: "학원법에 따라 수강 시작 전 전액 환불, 시작 후에는 경과 일수와 학습 회차에 따라 환불됩니다.", category: "POLICY", keywords: "환불,수강료,규정,학원법" },
      { question: "체험 수업이 가능한가요?", answer: "입학 상담 후 진단 테스트와 1회 체험 수업을 무료로 제공해 드립니다.", category: "GENERAL", keywords: "체험,무료,테스트,상담" },
      { question: "주차는 어떻게 하나요?", answer: "학원 앞에 2대까지 주차 가능하며 30분 무료입니다. 장시간은 인근 공영주차장을 이용해 주세요.", category: "LOCATION", keywords: "주차,차량,공영주차장" },
      { question: "결석하면 보강되나요?", answer: "수업 결석 시 1주 이내 보강을 별도 예약할 수 있습니다. 예약 페이지에서 보강 시간을 선택해 주세요.", category: "AFTERCARE", keywords: "결석,보강,수업,예약" },
    ],
    questions: [{ label: "학년을 알려주세요", type: "SELECT", options: JSON.stringify(["중1", "중2", "중3", "고1", "고2", "고3"]), required: true }],
    customers: 34,
    perDay: [2, 4],
    holidays: [{ offset: 16, reason: "학원 자체 시험일" }],
  },
];

async function main() {
  console.log("Resetting database…");
  await db.notificationLog.deleteMany();
  await db.notificationRule.deleteMany();
  await db.message.deleteMany();
  await db.supportTicket.deleteMany();
  await db.conversation.deleteMany();
  await db.payment.deleteMany();
  await db.leadActivity.deleteMany();
  await db.lead.deleteMany();
  await db.booking.deleteMany();
  await db.customer.deleteMany();
  await db.service.deleteMany();
  await db.serviceCategory.deleteMany();
  await db.staffHour.deleteMany();
  await db.staffService.deleteMany();
  await db.staff.deleteMany();
  await db.faq.deleteMany();
  await db.bookingQuestion.deleteMany();
  await db.holiday.deleteMany();
  await db.businessHour.deleteMany();
  await db.membership.deleteMany();
  await db.tenant.deleteMany();
  await db.user.deleteMany();

  const password = hashPassword("demo1234");
  const owner = await db.user.create({
    data: { email: "demo@reserveflow.ai", name: "회문", passwordHash: password },
  });

  const today = keyOf(new Date());
  const createdBookingCodes = new Set<string>();
  const summary: { tenant: string; bookings: number; revenue: number }[] = [];

  for (const [tenantIndexSeed, seed] of TENANTS.entries()) {
    console.log(`Seeding ${seed.name}…`);

    const tenant = await db.tenant.create({
      data: {
        slug: seed.slug,
        name: seed.name,
        businessType: seed.businessType,
        tagline: seed.tagline,
        description: seed.description,
        phone: seed.phone,
        address: seed.address,
        addressDetail: seed.addressDetail ?? null,
        mapUrl: `https://map.naver.com/p/search/${encodeURIComponent(seed.address)}`,
        depositEnabled: true,
        depositAmount: seed.depositAmount,
        cancellationPolicy: "방문 1일 전 오후 6시까지 무료 변경·취소가 가능합니다. 이후 취소는 예약금이 환불되지 않습니다.",
        latePolicy: "10분 이상 늦으시면 시술·진료가 축소되거나 예약이 취소될 수 있습니다.",
        parkingInfo: seed.parkingInfo,
        directions: seed.directions,
        prepNotice: seed.prepNotice,
        aftercareNotice: seed.aftercareNotice,
        assistantName: tenantIndexSeed === 1 ? "바른이" : tenantIndexSeed === 2 ? "그레이스" : "리저브",
        assistantTone: "FRIENDLY",
        afterHoursMessage: "지금은 영업시간 외입니다. 남겨주신 문의는 다음 영업일에 순차적으로 안내드립니다. 예약은 24시간 접수됩니다.",
        handoffPhone: seed.phone,
        brandColor: seed.color,
        leadTimeHours: 2,
        bookingWindowDays: 30,
        slotIntervalMin: 15,
        businessHours: {
          create: seed.hours.map((hour) => ({
            weekday: hour.weekday,
            openTime: hour.open,
            closeTime: hour.close,
            breakStart: hour.breakStart ?? null,
            breakEnd: hour.breakEnd ?? null,
            isClosed: hour.closed ?? false,
          })),
        },
        holidays: {
          create: seed.holidays.map((holiday) => ({ date: addDays(today, holiday.offset), reason: holiday.reason })),
        },
        faqs: {
          create: seed.faqs.map((faq, index) => ({ ...faq, sortOrder: index })),
        },
        bookingQuestions: {
          create: seed.questions.map((question, index) => ({
            label: question.label,
            type: question.type,
            options: question.options ?? null,
            required: question.required,
            sortOrder: index,
          })),
        },
        notificationRules: {
          create: [
            {
              kind: "CONFIRM",
              channel: "ALIMTALK",
              offsetMinutes: 0,
              template: `[{{매장명}}] {{고객명}}님, 예약이 확정되었습니다.\n• 서비스: {{서비스}}\n• 담당: {{담당자}}\n• 일시: {{날짜}} {{시간}}\n• 예약번호: {{예약번호}}\n방문 10분 전까지 도착 부탁드립니다.`,
              enabled: true,
            },
            {
              kind: "D1",
              channel: "ALIMTALK",
              offsetMinutes: 1440,
              template: `[{{매장명}}] 내일 {{시간}}에 {{서비스}} 예약이 있습니다.\n예약번호 {{예약번호}} · 변경/취소는 예약 조회에서 가능합니다.`,
              enabled: true,
            },
            {
              kind: "REMINDER",
              channel: "ALIMTALK",
              offsetMinutes: 120,
              template: `[{{매장명}}] {{고객명}}님, {{시간}} 예약이 2시간 남았습니다.\n오시는 길: {{주소}}`,
              enabled: true,
            },
            {
              kind: "CARE",
              channel: "ALIMTALK",
              offsetMinutes: 0,
              template: `[{{매장명}}] {{고객명}}님, 지난 방문 이후 {{서비스}} 재예약 시기를 안내드려요. 편한 시간에 예약해 주세요.`,
              enabled: false,
            },
          ],
        },
      },
      include: { serviceCategories: true },
    });

    // Categories + services
    const services: { id: string; name: string; price: number; duration: number; category: string; depositRequired: boolean }[] = [];
    for (const [categoryIndex, categorySeed] of seed.categories.entries()) {
      const category = await db.serviceCategory.create({
        data: { tenantId: tenant.id, name: categorySeed.name, sortOrder: categoryIndex },
      });
      for (const [serviceIndex, serviceSeed] of categorySeed.services.entries()) {
        const service = await db.service.create({
          data: {
            tenantId: tenant.id,
            categoryId: category.id,
            name: serviceSeed.name,
            description: serviceSeed.description,
            durationMin: serviceSeed.duration,
            bufferMin: 10,
            price: serviceSeed.price,
            depositRequired: Boolean(serviceSeed.deposit),
            sortOrder: serviceIndex,
            preparation: seed.businessType === "BEAUTY" ? "시술 전날 과도한 열기구 사용을 피해 주세요." : null,
            aftercare: seed.businessType === "BEAUTY" ? "48시간 동안 샴푸와 사우나를 피해 주세요." : null,
          },
        });
        services.push({
          id: service.id,
          name: service.name,
          price: service.price,
          duration: service.durationMin,
          category: categorySeed.name,
          depositRequired: Boolean(serviceSeed.deposit),
        });
      }
    }

    // Staff
    const staffRecords: { id: string; name: string; color: string; serviceIndexes: number[] }[] = [];
    for (const [staffIndex, staffSeed] of seed.staff.entries()) {
      const member = await db.staff.create({
        data: {
          tenantId: tenant.id,
          name: staffSeed.name,
          title: staffSeed.title,
          phone: `010-${int(2000, 9000)}-${int(1000, 9999)}`,
          email: `${["jieun", "haneul", "seoyun", "junyoung", "taeho", "jimin", "bora", "grace", "seohyun", "dohyun"][staffIndex % 10]}@${seed.slug}.kr`,
          color: staffSeed.color,
          sortOrder: staffIndex,
          bio: `${staffSeed.title} · 경력 ${int(3, 14)}년`,
        },
      });
      await db.staffService.createMany({
        data: staffSeed.services.map((serviceIndex) => ({ staffId: member.id, serviceId: services[serviceIndex].id })),
      });
      const shiftEnd = seed.hours.find((hour) => hour.weekday === 5)?.close ?? "19:00";
      await db.staffHour.createMany({
        data: [0, 1, 2, 3, 4, 5, 6].map((weekday) => ({
          staffId: member.id,
          weekday,
          startTime: seed.businessType === "ACADEMY" ? "14:00" : "10:00",
          endTime: weekday === 6 ? "17:00" : shiftEnd,
          isOff: weekday === 0,
        })),
      });
      staffRecords.push({ id: member.id, name: staffSeed.name, color: staffSeed.color, serviceIndexes: staffSeed.services });
    }

    await db.membership.create({ data: { userId: owner.id, tenantId: tenant.id, role: "OWNER" } });

    // Customers
    const usedPhones = new Set<string>();
    const customers: { id: string; name: string; phone: string; tags: string; visits: number; spent: number; noShow: number; lastVisit: Date | null }[] = [];
    for (let index = 0; index < seed.customers; index += 1) {
      const name = personName();
      const customerPhone = phone(usedPhones, index + 1);
      const isVip = chance(0.12);
      const isRegular = !isVip && chance(0.3);
      const createdAt = new Date(Date.now() - int(20, 300) * DAY);
      const customer = await db.customer.create({
        data: {
          tenantId: tenant.id,
          name,
          phone: customerPhone,
          email: chance(0.4) ? `${["min", "seo", "hyun", "ji", "yu"][int(0, 4)]}${int(100, 999)}@naver.com` : null,
          birthday: `${pad(int(1, 12))}-${pad(int(1, 28))}`,
          tags: isVip ? "VIP,단골" : isRegular ? "단골" : "",
          source: pick(["PORTAL", "WIDGET", "PHONE", "WALK_IN", "REFERRAL"]),
          memo: chance(0.35) ? pick(["두피 민감 — 저자극 제품 사용", "조용한 자리 선호", "커피 대신 차 제공", "예약 시간 엄수, 알림톡 확인 빠름", "향료 없는 제품 요청"]) : null,
          createdAt,
        },
      });
      customers.push({ id: customer.id, name, phone: customerPhone, tags: isVip ? "VIP,단골" : isRegular ? "단골" : "", visits: 0, spent: 0, noShow: 0, lastVisit: null });
    }

    // Bookings
    const bookingsToCreate: {
      tenantId: string;
      code: string;
      customerId: string;
      serviceId: string;
      staffId: string;
      startAt: Date;
      endAt: Date;
      status: string;
      channel: string;
      price: number;
      depositAmount: number;
      paymentStatus: string;
      requestNote: string | null;
      reminderSent: boolean;
      d1Sent: boolean;
    }[] = [];

    const busy = new Map<string, { start: number; end: number }[]>();
    const staffStats = new Map<string, { count: number; revenue: number; noShow: number }>();

    for (let dayOffset = -75; dayOffset <= 21; dayOffset += 1) {
      const dateKey = addDays(today, dayOffset);
      const weekday = weekdayOf(dateKey);
      const dayHours = seed.hours.find((hour) => hour.weekday === weekday);
      if (!dayHours || dayHours.closed) continue;
      if (seed.holidays.some((holiday) => addDays(today, holiday.offset) === dateKey)) continue;

      const open = minutes(dayHours.open);
      const close = minutes(dayHours.close);
      const breakStart = dayHours.breakStart ? minutes(dayHours.breakStart) : null;
      const breakEnd = dayHours.breakEnd ? minutes(dayHours.breakEnd) : null;
      const target = dayOffset === 0 ? int(seed.perDay[0] + 2, seed.perDay[1] + 2) : dayOffset > 14 ? int(seed.perDay[0], seed.perDay[1] - 1) : int(seed.perDay[0], seed.perDay[1]);
      let createdToday = 0;
      const nowShifted = new Date(Date.now() + KST);
      const nowMinutes = nowShifted.getUTCHours() * 60 + nowShifted.getUTCMinutes();

      // Today already has a few finished appointments so the dashboard/analytics
      // screens show real morning revenue instead of an empty day.
      if (dayOffset === 0) {
        const morningSpecs = [
          { staffIndex: 0, startOffset: 0 },
          { staffIndex: 1, startOffset: 30 },
          { staffIndex: 2, startOffset: 60 },
        ];
        for (const spec of morningSpecs) {
          const staffMember = staffRecords[spec.staffIndex % staffRecords.length];
          const service = services[pick(staffMember.serviceIndexes)];
          const start = open + spec.startOffset;
          const end = start + service.duration + 10;
          if (end > close || nowMinutes < start + service.duration) continue;
          const busyKey = `${dateKey}:${staffMember.id}`;
          const busyList = busy.get(busyKey) ?? [];
          if (busyList.some((slot) => slot.start < end && start < slot.end)) continue;
          busyList.push({ start, end });
          busy.set(busyKey, busyList);

          const customer = pick(customers);
          let bookingCode = code();
          while (createdBookingCodes.has(bookingCode)) bookingCode = code();
          createdBookingCodes.add(bookingCode);
          const depositAmount = service.depositRequired ? seed.depositAmount : 0;
          bookingsToCreate.push({
            tenantId: tenant.id,
            code: bookingCode,
            customerId: customer.id,
            serviceId: service.id,
            staffId: staffMember.id,
            startAt: instant(dateKey, hhmm(start)),
            endAt: instant(dateKey, hhmm(start + service.duration)),
            status: "COMPLETED",
            channel: pick(["PORTAL", "WIDGET", "PHONE"]),
            price: service.price,
            depositAmount,
            paymentStatus: depositAmount > 0 ? "PAID" : "NONE",
            requestNote: null,
            reminderSent: true,
            d1Sent: true,
          });
          customer.visits += 1;
          customer.spent += service.price;
          customer.lastVisit = instant(dateKey, hhmm(start));
          createdToday += 1;
          const stat = staffStats.get(staffMember.id) ?? { count: 0, revenue: 0, noShow: 0 };
          stat.count += 1;
          stat.revenue += service.price;
          staffStats.set(staffMember.id, stat);
        }
      }

      for (let attempt = 0; attempt < target * 5 && createdToday < target; attempt += 1) {
        const staffMember = pick(staffRecords);
        const serviceIndex = pick(staffMember.serviceIndexes);
        const service = services[serviceIndex];
        const start = Math.round(int(open, Math.max(open, close - service.duration)) / 15) * 15;
        const end = start + service.duration + 10;

        if (breakStart !== null && breakEnd !== null) {
          if (start < breakEnd && breakStart < end) continue;
        }
        const key = `${dateKey}:${staffMember.id}`;
        const list = busy.get(key) ?? [];
        if (list.some((slot) => slot.start < end && start < slot.end)) continue;

        const customer = pick(customers);
        let status: string;
        if (dayOffset < 0) {
          const roll = rand();
          status = roll < 0.86 ? "COMPLETED" : roll < 0.93 ? "NO_SHOW" : "CANCELLED";
        } else if (dayOffset === 0) {
          status = start < nowMinutes ? (chance(0.93) ? "COMPLETED" : "NO_SHOW") : chance(0.9) ? "CONFIRMED" : "PENDING";
        } else {
          status = chance(0.86) ? "CONFIRMED" : "PENDING";
        }

        const depositAmount = service.depositRequired ? seed.depositAmount : 0;
        const paymentStatus = depositAmount > 0 ? (status === "CANCELLED" ? (chance(0.5) ? "REFUNDED" : "PAID") : "PAID") : "NONE";

        list.push({ start, end });
        busy.set(key, list);
        createdToday += 1;

        let bookingCode = code();
        while (createdBookingCodes.has(bookingCode)) bookingCode = code();
        createdBookingCodes.add(bookingCode);

        bookingsToCreate.push({
          tenantId: tenant.id,
          code: bookingCode,
          customerId: customer.id,
          serviceId: service.id,
          staffId: staffMember.id,
          startAt: instant(dateKey, hhmm(start)),
          endAt: instant(dateKey, hhmm(start + service.duration)),
          status,
          channel: pick(["PORTAL", "PORTAL", "WIDGET", "PHONE", "ADMIN", "WALK_IN"]),
          price: service.price,
          depositAmount,
          paymentStatus,
          requestNote: chance(0.22) ? pick(["조용한 자리 부탁드려요", "주차 등록 필요합니다", "시술 전 상담 희망", "향료 없는 제품으로 부탁드려요", "처음 방문이라 친절한 안내 부탁드립니다"]) : null,
          reminderSent: dayOffset >= 0 && chance(0.4),
          d1Sent: dayOffset <= 1 && dayOffset >= 0 && chance(0.6),
        });

        const stat = staffStats.get(staffMember.id) ?? { count: 0, revenue: 0, noShow: 0 };
        stat.count += 1;
        if (status === "COMPLETED") stat.revenue += service.price;
        if (status === "NO_SHOW") stat.noShow += 1;
        staffStats.set(staffMember.id, stat);

        if (status === "COMPLETED") {
          customer.visits += 1;
          customer.spent += service.price;
          if (!customer.lastVisit || instant(dateKey, hhmm(start)) > customer.lastVisit) customer.lastVisit = instant(dateKey, hhmm(start));
        }
        if (status === "NO_SHOW") customer.noShow += 1;
      }
    }

    await db.booking.createMany({ data: bookingsToCreate });

    // Customer aggregates
    for (const customer of customers) {
      await db.customer.update({
        where: { id: customer.id },
        data: {
          visitCount: customer.visits,
          totalSpent: customer.spent,
          noShowCount: customer.noShow,
          lastVisitAt: customer.lastVisit,
          tags: customer.tags || (customer.visits >= 6 ? "단골" : ""),
        },
      });
    }

    // Payments for deposits
    const createdBookings = await db.booking.findMany({
      where: { tenantId: tenant.id, depositAmount: { gt: 0 } },
      select: { id: true, customerId: true, depositAmount: true, startAt: true, paymentStatus: true },
    });
    await db.payment.createMany({
      data: createdBookings.map((booking, index) => ({
        tenantId: tenant.id,
        bookingId: booking.id,
        customerId: booking.customerId,
        amount: booking.depositAmount,
        method: pick(["CARD", "CARD", "KAKAO_PAY", "NAVER_PAY"]),
        status: booking.paymentStatus === "REFUNDED" ? "REFUNDED" : "PAID",
        provider: "MOCK",
        receiptNo: `RF-${seed.slug.slice(0, 3).toUpperCase()}-${keyOf(booking.startAt).replace(/-/g, "")}-${String(100000 + index)}`,
        cardLast4: String(int(1000, 9999)),
        paidAt: new Date(booking.startAt.getTime() - int(1, 9) * DAY),
        refundedAt: booking.paymentStatus === "REFUNDED" ? new Date(booking.startAt.getTime() - DAY) : null,
      })),
    });

    // Leads + activities
    const leadStages = ["NEW", "NEW", "NEW", "CONFIRMED", "CONFIRMED", "VISITED", "VISITED", "CHURNED", "CARE", "CARE"];
    for (let index = 0; index < (seed.businessType === "ACADEMY" ? 18 : 26); index += 1) {
      const customer = pick(customers);
      const stage = leadStages[index % leadStages.length];
      const service = pick(services);
      const owner = pick(staffRecords);
      const createdAt = new Date(Date.now() - int(1, 45) * DAY);
      const lead = await db.lead.create({
        data: {
          tenantId: tenant.id,
          customerId: chance(0.7) ? customer.id : null,
          name: customer.name,
          phone: customer.phone,
          stage,
          source: pick(["PORTAL", "WIDGET", "PHONE", "REFERRAL"]),
          interestId: service.id,
          ownerId: owner.id,
          value: service.price,
          note: pick([
            "주말 오전 상담 희망. 가격표 안내 완료.",
            "첫 방문 전 상담 요청. 예약금 안내 필요.",
            "친구 소개로 문의. 2인 예약 가능 여부 확인 필요.",
            "카카오 채널로 문의. 담당자 지정 요청.",
            "재방문 의사 있음. 12월 중 예약 예정.",
          ]),
          nextActionAt: stage === "CARE" ? new Date(Date.now() + int(1, 10) * DAY) : chance(0.6) ? new Date(Date.now() + int(-2, 7) * DAY) : null,
          lastContactAt: new Date(Date.now() - int(0, 12) * DAY),
          createdAt,
        },
      });
      const activities = int(1, 4);
      for (let activityIndex = 0; activityIndex < activities; activityIndex += 1) {
        await db.leadActivity.create({
          data: {
            leadId: lead.id,
            type: pick(["NOTE", "CALL", "SMS", "STAGE"]),
            body: pick([
              "전화 상담 완료 — 예약 가능 시간 안내",
              "가격 문의 답변 발송",
              "예약 페이지 링크 전달",
              "방문 후 만족도 확인 문자 발송",
              "재방문 리콜 예정",
            ]),
            actor: pick([owner.name, "김데스크", "시스템"]),
            createdAt: new Date(createdAt.getTime() + activityIndex * DAY),
          },
        });
      }
    }

    // AI conversations
    const conversationScripts: { visitor: string; messages: [string, string][] }[] = [
      {
        visitor: "김서연",
        messages: [
          ["주차 되나요?", seed.businessType === "BEAUTY" ? "건물 지하 주차장을 이용하실 수 있고 2시간까지 무료입니다. 데스크에서 등록을 도와드릴게요." : "건물 지하 2층 전용 주차 공간이 있으며 진료 시 2시간 무료입니다."],
          ["내일 오후 3시 예약 가능해요?", "내일 오후 3시 예약 가능합니다. 예약 페이지에서 바로 확정하실 수 있어요."],
        ],
      },
      {
        visitor: "익명 방문자",
        messages: [
          ["예약금 얼마예요?", `예약금은 ${seed.depositAmount.toLocaleString("ko-KR")}원이며 방문 시 결제 금액에서 차감됩니다. 1일 전까지 취소하면 전액 환불됩니다.`],
          ["취소는 어떻게 해요?", "예약번호와 연락처로 예약 조회에서 변경·취소하실 수 있습니다."],
        ],
      },
      {
        visitor: "이도윤",
        messages: [
          ["오늘 영업해요?", "오늘은 영업일입니다. 예약 페이지에서 실시간 잔여 시간을 확인하실 수 있어요."],
        ],
      },
    ];

    for (const [index, script] of conversationScripts.entries()) {
      const startedAt = new Date(Date.now() - int(0, 6) * DAY - index * 3 * 3600_000);
      const conversation = await db.conversation.create({
        data: {
          tenantId: tenant.id,
          sessionId: `seed-${seed.slug}-${index}`,
          visitorName: script.visitor === "익명 방문자" ? null : script.visitor,
          phone: script.visitor === "익명 방문자" ? null : pick(customers).phone,
          status: chance(0.2) ? "HANDOFF" : "CLOSED",
          afterHours: chance(0.3),
          resolved: chance(0.7),
          startedAt,
          lastMessageAt: new Date(startedAt.getTime() + script.messages.length * 90_000),
        },
      });
      let cursor = startedAt;
      for (const [question, answer] of script.messages) {
        await db.message.create({ data: { conversationId: conversation.id, role: "USER", content: question, createdAt: cursor } });
        cursor = new Date(cursor.getTime() + 45_000);
        await db.message.create({ data: { conversationId: conversation.id, role: "ASSISTANT", content: answer, intent: "FAQ", createdAt: cursor } });
        cursor = new Date(cursor.getTime() + 60_000);
      }
      if (conversation.status === "HANDOFF") {
        await db.supportTicket.create({
          data: {
            tenantId: tenant.id,
            conversationId: conversation.id,
            name: script.visitor === "익명 방문자" ? null : script.visitor,
            phone: pick(customers).phone,
            topic: "상담원 연결 요청",
            message: "예약금 결제 후 일정 변경을 상담하고 싶습니다.",
            status: chance(0.5) ? "OPEN" : "ANSWERED",
            createdAt: conversation.lastMessageAt,
          },
        });
      }
    }

    // Notification logs for upcoming / recent bookings
    const sampleBookings = await db.booking.findMany({
      where: { tenantId: tenant.id, status: { in: ["CONFIRMED", "COMPLETED"] } },
      include: { customer: true, service: true, staff: true },
      orderBy: { startAt: "desc" },
      take: 24,
    });
    await db.notificationLog.createMany({
      data: sampleBookings.map((booking, index) => ({
        tenantId: tenant.id,
        bookingId: booking.id,
        customerId: booking.customerId,
        channel: chance(0.85) ? "ALIMTALK" : "SMS",
        kind: index % 3 === 0 ? "D1" : index % 3 === 1 ? "CONFIRM" : "REMINDER",
        recipient: booking.customer.phone.replace(/(\d{3})-(\d{3,4})-(\d{4})/, "$1-****-$3"),
        template: "seed",
        body: `[${seed.name}] ${booking.customer.name}님, ${booking.service.name} 예약 안내드립니다.\n일시: ${keyOf(booking.startAt)} ${hhmm(new Date(booking.startAt.getTime() + KST).getUTCHours() * 60 + new Date(booking.startAt.getTime() + KST).getUTCMinutes())}\n예약번호: ${booking.code}`,
        status: chance(0.94) ? "SENT" : "FAILED",
        sentAt: new Date(booking.startAt.getTime() - int(1, 26) * 3600_000),
      })),
    });

    const revenue = [...staffStats.values()].reduce((sum, stat) => sum + stat.revenue, 0);
    summary.push({ tenant: seed.name, bookings: bookingsToCreate.length, revenue });
  }

  // A manager account so role-based access can be demonstrated.
  const manager = await db.user.create({
    data: { email: "manager@reserveflow.ai", name: "김하늘", passwordHash: password },
  });
  const salon = await db.tenant.findUnique({ where: { slug: "salon-muse" } });
  if (salon) {
    await db.membership.create({ data: { userId: manager.id, tenantId: salon.id, role: "MANAGER" } });
    const salonStaff = await db.staff.findFirst({ where: { tenantId: salon.id, name: "김하늘" } });
    if (salonStaff) await db.staff.update({ where: { id: salonStaff.id }, data: { userId: manager.id, email: manager.email } });
  }

  console.log("");
  for (const row of summary) {
    console.log(`  ${row.tenant}: ${row.bookings} bookings · ${row.revenue.toLocaleString("ko-KR")}원 revenue`);
  }
  console.log("");
  console.log("Demo accounts");
  console.log("  대표(전체 매장): demo@reserveflow.ai / demo1234");
  console.log("  매니저(살롱 뮤즈): manager@reserveflow.ai / demo1234");
  console.log("  예약 페이지: /book/salon-muse, /book/barun-dental, /book/grace-academy");
}

main()
  .catch((error) => {
    console.error(error);
    process.exit(1);
  })
  .finally(async () => {
    await db.$disconnect();
  });
