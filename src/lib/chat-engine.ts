import { db } from "@/lib/db";
import type { SlotOption } from "@/lib/availability";
import { formatCurrency, formatDuration } from "@/lib/format";
import { isOpenAt } from "@/lib/notifications";
import { addDaysKey, formatDateKo, formatTimeKo, todayKey, weekdayKo, weekdayOfKey } from "@/lib/time";

export type AssistantAction = {
  type: "BOOKING" | "LOOKUP" | "HANDOFF";
  label: string;
  href?: string;
};

export type AssistantReply = {
  reply: string;
  suggestions: string[];
  intent: string;
  action?: AssistantAction;
  handoff: boolean;
  afterHours: boolean;
  sources: string[];
  model: "kb" | "llm";
  afterHoursNote?: string;
};

type HistoryItem = { role: "user" | "assistant"; content: string };

type AssistantContext = Awaited<ReturnType<typeof loadAssistantContext>>;

function normalize(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ").trim();
}

function compact(text: string): string {
  return normalize(text).replace(/[^\p{L}\p{N}]/gu, "");
}

function includesAny(haystack: string, needles: string[]): boolean {
  return needles.some((needle) => haystack.includes(compact(needle)));
}

const INTENT_WORDS: { intent: string; words: string[] }[] = [
  { intent: "HANDOFF", words: ["상담원", "사람", "직원", "연결", "전화", "문의", "카톡", "카카오", "대표", "원장님께"] },
  { intent: "CANCEL", words: ["취소", "변경", "환불", "미루", "연기", "바꾸"] },
  { intent: "POLICY", words: ["노쇼", "예약금", "위약금", "규정", "정책", "노쇼비", "패널티", "환불규정"] },
  { intent: "PRICE", words: ["가격", "얼마", "비용", "금액", "가격표", "할인", "쿠폰", "시술비", "진료비", "수강료"] },
  { intent: "LOCATION", words: ["위치", "주소", "어디", "오시는", "찾아", "지하철", "주차", "주차장", "버스", "역"] },
  { intent: "HOURS", words: ["영업시간", "몇시", "언제", "오픈", "마감", "휴무", "쉬는", "영업", "열어", "점심시간"] },
  { intent: "PREP", words: ["준비", "주의", "전날", "시술 전", "수술 전", "금식", "가져", "준비물", "전에"] },
  { intent: "AFTERCARE", words: ["시술 후", "관리", "사후", "회복", "붓기", "주의사항", "샴푸", "세안"] },
  { intent: "STAFF", words: ["원장", "선생님", "디자이너", "누가", "담당", "실장", "쌤"] },
  { intent: "BOOKING", words: ["예약", "가능한", "시간", "자리", "빈", "언제쯤", "당일", "오늘", "내일"] },
  { intent: "GREETING", words: ["안녕", "하이", "반가", "hello", "hi"] },
  { intent: "THANKS", words: ["고마", "감사", "땡큐", "수고"] },
];

function detectIntent(text: string): string {
  const c = compact(text);
  let best = { intent: "UNKNOWN", score: 0 };
  for (const group of INTENT_WORDS) {
    let score = 0;
    for (const word of group.words) {
      if (c.includes(compact(word))) score += compact(word).length > 2 ? 2 : 1;
    }
    if (score > best.score) best = { intent: group.intent, score };
  }
  return best.score > 0 ? best.intent : "UNKNOWN";
}

function matchFaq(text: string, faqs: { question: string; answer: string; category: string; keywords: string }[]) {
  const c = compact(text);
  let best: { faq: (typeof faqs)[number]; score: number } | null = null;
  for (const faq of faqs) {
    let score = 0;
    for (const keyword of faq.keywords.split(",").map((k) => k.trim()).filter(Boolean)) {
      if (c.includes(compact(keyword))) score += 3;
    }
    for (const token of faq.question.split(/[\s,.?!/]+/).filter((t) => t.length >= 2)) {
      if (c.includes(compact(token))) score += 1;
    }
    if (!best || score > best.score) best = { faq, score };
  }
  return best && best.score >= 3 ? best : null;
}

function parseRequestedDate(text: string): string | null {
  const today = todayKey();
  if (/오늘/.test(text)) return today;
  if (/내일/.test(text)) return addDaysKey(today, 1);
  if (/모레/.test(text)) return addDaysKey(today, 2);
  const weekdayMatch = text.match(/(일|월|화|수|목|금|토)요일/);
  if (weekdayMatch) {
    const target = ["일", "월", "화", "수", "목", "금", "토"].indexOf(weekdayMatch[1]);
    for (let i = 1; i <= 7; i += 1) {
      const key = addDaysKey(today, i);
      if (weekdayOfKey(key) === target) return key;
    }
  }
  const dateMatch = text.match(/(\d{1,2})\s*[\/월]\s*(\d{1,2})/);
  if (dateMatch) {
    const month = Number(dateMatch[1]);
    const day = Number(dateMatch[2]);
    const year = Number(today.slice(0, 4));
    const key = `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    if (key >= today) return key;
    return `${year + 1}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  }
  return null;
}

function matchService(
  text: string,
  services: { id: string; name: string; price: number; durationMin: number; description: string | null; preparation?: string | null; aftercare?: string | null }[],
) {
  const c = compact(text);
  const hits = services.filter((s) => c.includes(compact(s.name)) || compact(s.name).split("").every((ch) => c.includes(ch)));
  if (hits.length) return hits.sort((a, b) => b.name.length - a.name.length)[0];
  const partial = services.filter((s) => {
    const tokens = s.name.split(/[\s/·()]+/).filter((t) => t.length >= 2);
    return tokens.some((t) => c.includes(compact(t)));
  });
  return partial[0] ?? null;
}

export async function loadAssistantContext(tenantId: string) {
  const tenant = await db.tenant.findUnique({
    where: { id: tenantId },
    include: {
      faqs: { where: { isActive: true }, orderBy: { sortOrder: "asc" } },
      services: {
        where: { isActive: true },
        include: { category: true },
        orderBy: [{ sortOrder: "asc" }, { price: "asc" }],
      },
      staff: { where: { isActive: true }, orderBy: [{ sortOrder: "asc" }] },
      businessHours: { orderBy: { weekday: "asc" } },
      bookingQuestions: { orderBy: { sortOrder: "asc" } },
    },
  });
  return tenant;
}

function hoursSummary(ctx: NonNullable<AssistantContext>): string {
  const names = ["일", "월", "화", "수", "목", "금", "토"];
  const lines: string[] = [];
  for (const day of [1, 2, 3, 4, 5, 6, 0]) {
    const row = ctx.businessHours.find((h) => h.weekday === day);
    if (!row || row.isClosed) {
      lines.push(`${names[day]}요일 휴무`);
      continue;
    }
    const breakText = row.breakStart && row.breakEnd ? ` (휴게 ${row.breakStart}–${row.breakEnd})` : "";
    lines.push(`${names[day]} ${row.openTime}–${row.closeTime}${breakText}`);
  }
  return lines.join("\n");
}

function availableDateLine(slots: SlotOption[], date: string): string {
  const picks = slots.slice(0, 4).map((s) => s.time);
  return `${formatDateKo(date)} ${picks.join(", ")}`;
}

function buildSuggestions(intent: string, ctx: NonNullable<AssistantContext>, afterHours: boolean): string[] {
  const cheapest = [...ctx.services].sort((a, b) => a.price - b.price)[0];
  const base = ["예약 가능한 시간 알려줘", "가격 알려줘", "주차 되나요?"];
  switch (intent) {
    case "PRICE":
      return ["예약하러 갈게요", "주차 되나요?", "오늘 영업해요?"];
    case "LOCATION":
      return ["예약 가능한 시간 알려줘", "주차 요금 알려줘", "영업시간 알려줘"];
    case "HOURS":
      return ["예약 가능한 시간 알려줘", "일요일도 해요?", "가격 알려줘"];
    case "BOOKING":
      return ["다른 날짜도 볼래요", "가격 알려줘", "담당자 지정할 수 있어요?"];
    case "POLICY":
      return ["예약금 얼마예요?", "어떻게 취소해요?", "예약하러 갈게요"];
    case "PREP":
      return ["시술 후 관리 알려줘", "예약 가능한 시간 알려줘", "주차 되나요?"];
    case "CANCEL":
      return ["예약 조회하러 갈게요", "취소 규정 알려줘", "다시 예약할래요"];
    default:
      if (afterHours) return ["상담원 연결해 주세요", "내일 예약 가능해요?", "가격 알려줘"];
      return cheapest ? [`${cheapest.name} 가격 알려줘`, ...base.slice(0, 2)] : base;
  }
}

function kbAnswer(input: {
  message: string;
  ctx: NonNullable<AssistantContext>;
  afterHours: { open: boolean; reason?: string };
}): { text: string; intent: string; action?: AssistantAction; sources: string[]; handoff: boolean } {
  const { message, ctx, afterHours } = input;
  const intent = detectIntent(message);
  const faq = matchFaq(message, ctx.faqs);
  const service = matchService(message, ctx.services);
  const sources: string[] = [];
  const bookingAction: AssistantAction = { type: "BOOKING", label: "예약 페이지 열기", href: `/book/${ctx.slug}` };

  if (faq) {
    sources.push(faq.faq.question);
    let text = faq.faq.answer;
    if (intent === "BOOKING") {
      text += `\n\n예약은 아래 버튼에서 바로 가능해요.`;
      return { text, intent: "FAQ", action: bookingAction, sources, handoff: false };
    }
    return { text, intent: "FAQ", sources, handoff: false };
  }

  switch (intent) {
    case "HOURS":
      return {
        text: `${ctx.name} 영업시간입니다.\n${hoursSummary(ctx)}\n\n공휴일·임시휴무는 예약 페이지 상단에 실시간 반영됩니다.`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    case "LOCATION":
      return {
        text: `오시는 길 안내드릴게요.\n· 주소: ${ctx.address}${ctx.addressDetail ? ` ${ctx.addressDetail}` : ""}\n· 주차: ${ctx.parkingInfo ?? "주차 안내는 매장으로 문의 부탁드립니다."}\n· 안내: ${ctx.directions ?? "대중교통 이용 시 매장으로 연락 주세요."}`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    case "PRICE": {
      if (service) {
        return {
          text: `${service.name}은(는) ${formatCurrency(service.price)}이며 소요 시간은 ${formatDuration(service.durationMin)}입니다.\n${service.description ?? ""}\n\n다른 메뉴 가격도 함께 비교해 보실 수 있어요.`,
          intent,
          sources,
          handoff: false,
          action: bookingAction,
        };
      }
      const top = ctx.services.slice(0, 5).map((s) => `· ${s.name} — ${formatCurrency(s.price)} (${formatDuration(s.durationMin)})`);
      return {
        text: `대표 메뉴 가격 안내입니다.\n${top.join("\n")}\n\n전체 메뉴와 상세 금액은 예약 페이지에서 확인하실 수 있어요.`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    }
    case "BOOKING": {
      if (!service) {
        return {
          text: `예약은 아래 버튼에서 30초면 완료됩니다.\n원하시는 메뉴와 날짜를 고르시면 실시간 잔여 시간이 바로 보여요.\n\n${ctx.depositEnabled ? `예약 확정을 위해 예약금 ${formatCurrency(ctx.depositAmount)}이 결제됩니다.` : "별도 예약금 없이 확정됩니다."}`,
          intent,
          sources,
          handoff: false,
          action: bookingAction,
        };
      }
      return {
        text: `${service.name} 예약 가능 시간을 확인해 드릴게요. 아래 버튼을 누르면 날짜별 실시간 잔여 시간이 표시됩니다.\n\n${ctx.depositEnabled ? `예약금 ${formatCurrency(ctx.depositAmount)} 결제 후 확정됩니다.` : "예약금 없이 확정됩니다."}`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    }
    case "CANCEL":
      return {
        text: `예약 변경·취소는 예약번호와 연락처로 조회하실 수 있어요.\n${ctx.cancellationPolicy ?? "방문 1일 전까지 무료로 변경·취소 가능합니다."}\n\n당일 취소는 예약금이 환불되지 않을 수 있습니다.`,
        intent,
        sources,
        handoff: false,
        action: { type: "LOOKUP", label: "예약 조회하기", href: `/book/lookup?tenant=${ctx.slug}` },
      };
    case "POLICY":
      return {
        text: `${ctx.cancellationPolicy ?? "방문 1일 전까지 무료 변경·취소가 가능합니다."}\n${ctx.depositEnabled ? `· 예약금: ${formatCurrency(ctx.depositAmount)} (방문 시 결제 금액에서 차감)` : "· 예약금 없음"}\n${ctx.latePolicy ?? "· 10분 이상 늦으시면 시술이 축소되거나 취소될 수 있습니다."}`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    case "PREP":
      return {
        text: `${ctx.prepNotice ?? "방문 전 준비사항은 매장으로 문의해 주세요."}\n${service?.preparation ? `\n· ${service.name}: ${service.preparation}` : ""}\n\n예약 확인 문자에 준비사항이 함께 발송됩니다.`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    case "AFTERCARE":
      return {
        text: `${ctx.aftercareNotice ?? "시술 후 관리 안내는 시술 완료 시 문자로 발송됩니다."}\n${service?.aftercare ? `\n· ${service.name}: ${service.aftercare}` : ""}`,
        intent,
        sources,
        handoff: false,
      };
    case "STAFF": {
      const list = ctx.staff.slice(0, 5).map((s) => `· ${s.name}${s.title ? ` ${s.title}` : ""}`);
      return {
        text: `담당자를 지정해 예약하실 수 있어요.\n${list.join("\n")}\n\n예약 페이지 3단계에서 원하시는 담당자를 선택하시면 됩니다.`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    }
    case "HANDOFF":
      return {
        text: `상담원 연결을 요청드렸어요. 영업시간 내에 ${ctx.phone}으로 연락드립니다.\n급하신 경우 ${ctx.phone}으로 직접 전화 주셔도 됩니다.`,
        intent,
        sources,
        handoff: true,
      };
    case "GREETING":
      return {
        text: `안녕하세요! ${ctx.name} ${ctx.assistantName}입니다.\n예약, 가격, 오시는 길, 시술 전후 주의사항까지 바로 안내드릴게요. 무엇이 궁금하세요?`,
        intent,
        sources,
        handoff: false,
        action: bookingAction,
      };
    case "THANKS":
      return { text: "도움이 되었다니 다행이에요. 예약 관련해서 더 궁금한 점 있으면 언제든 말씀 주세요.", intent, sources, handoff: false, action: bookingAction };
    default:
      return {
        text: afterHours.open
          ? `말씀하신 내용을 정확히 확인하려면 매장 확인이 필요해요. 상담원에게 연결해 드릴까요? 원하시면 예약 페이지에서 바로 시간을 잡으실 수도 있습니다.`
          : `지금은 영업시간이 아니라 바로 답변드리기 어려운 부분이에요. 남겨주시면 다음 영업일에 확인해 연락드릴게요. 예약은 24시간 가능합니다.`,
        intent,
        sources,
        handoff: !afterHours.open,
        action: bookingAction,
      };
  }
}

async function llmAnswer(input: {
  message: string;
  history: HistoryItem[];
  ctx: NonNullable<AssistantContext>;
  kb: { text: string; intent: string; action?: AssistantAction; sources: string[]; handoff: boolean };
}): Promise<string | null> {
  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) return null;
  const baseUrl = (process.env.OPENAI_BASE_URL ?? "https://api.openai.com/v1").replace(/\/$/, "");
  const model = process.env.OPENAI_MODEL ?? "gpt-4o-mini";

  const { ctx } = input;
  const knowledge = [
    `매장명: ${ctx.name}`,
    `업종: ${ctx.businessType}`,
    `주소: ${ctx.address} ${ctx.addressDetail ?? ""}`,
    `전화: ${ctx.phone}`,
    `영업시간:\n${hoursSummary(ctx)}`,
    `주차: ${ctx.parkingInfo ?? "안내 없음"}`,
    `오시는 길: ${ctx.directions ?? "안내 없음"}`,
    `예약 정책: ${ctx.cancellationPolicy ?? "1일 전까지 무료 취소"}`,
    `예약금: ${ctx.depositEnabled ? formatCurrency(ctx.depositAmount) : "없음"}`,
    `방문 전 준비: ${ctx.prepNotice ?? "-"}`,
    `시술 후 관리: ${ctx.aftercareNotice ?? "-"}`,
    `서비스:\n${ctx.services.map((s) => `- ${s.name} / ${formatCurrency(s.price)} / ${s.durationMin}분`).join("\n")}`,
    `FAQ:\n${ctx.faqs.map((f) => `Q. ${f.question}\nA. ${f.answer}`).join("\n")}`,
  ].join("\n");

  const messages = [
    {
      role: "system" as const,
      content: `당신은 ${ctx.name}의 24시간 예약·상담 AI "${ctx.assistantName}"입니다. 아래 매장 정보만 근거로 한국어 존댓말로 3문장 이내로 간결하게 답하세요. 정보에 없는 내용은 추측하지 말고 상담원 연결을 안내하세요. 예약을 원하면 예약 페이지(/book/${ctx.slug})를 안내하세요. 이모지는 쓰지 마세요.\n\n[매장 정보]\n${knowledge}`,
    },
    ...input.history.slice(-6).map((h) => ({ role: h.role, content: h.content })),
    { role: "user" as const, content: input.message },
  ];

  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 12_000);
    const response = await fetch(`${baseUrl}/chat/completions`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${apiKey}` },
      body: JSON.stringify({ model, messages, temperature: 0.3, max_tokens: 400 }),
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!response.ok) return null;
    const data = (await response.json()) as { choices?: { message?: { content?: string } }[] };
    const content = data.choices?.[0]?.message?.content?.trim();
    if (!content) return null;
    // Keep the grounded answer but never leak prompt artefacts.
    return content.replace(/^\[매장 정보\][\s\S]*$/m, "").trim() || null;
  } catch {
    return null;
  }
}

export async function generateReply(input: {
  tenantId: string;
  message: string;
  history?: HistoryItem[];
  useLlm?: boolean;
}): Promise<AssistantReply> {
  const ctx = await loadAssistantContext(input.tenantId);
  if (!ctx) {
    return {
      reply: "매장 정보를 불러오지 못했습니다.",
      suggestions: [],
      intent: "ERROR",
      handoff: false,
      afterHours: false,
      sources: [],
      model: "kb",
    };
  }

  const afterHours = await isOpenAt(ctx.id, new Date());
  const kb = kbAnswer({ message: input.message, ctx, afterHours });
  let replyText = kb.text;
  let model: "kb" | "llm" = "kb";

  if (input.useLlm !== false) {
    const llm = await llmAnswer({ message: input.message, history: input.history ?? [], ctx, kb });
    if (llm) {
      replyText = llm;
      model = "llm";
    }
  }

  const afterHoursNote =
    !afterHours.open && ctx.afterHoursMessage
      ? ctx.afterHoursMessage.replace(/\{\{\s*reason\s*\}\}/g, afterHours.reason ?? "영업시간 외")
      : !afterHours.open
        ? `지금은 영업시간 외입니다${afterHours.reason ? ` (${afterHours.reason})` : ""}. 예약은 24시간 접수되며, 상담은 다음 영업일에 순차적으로 도와드립니다.`
        : undefined;

  const needsAction = kb.intent === "BOOKING" || kb.intent === "FAQ" || kb.intent === "PRICE";
  const action = kb.action ?? (needsAction ? { type: "BOOKING" as const, label: "예약하기", href: `/book/${ctx.slug}` } : undefined);

  return {
    reply: replyText,
    suggestions: buildSuggestions(kb.intent, ctx, !afterHours.open),
    intent: kb.intent,
    action,
    handoff: kb.handoff,
    afterHours: !afterHours.open,
    sources: kb.sources,
    model,
    afterHoursNote,
  };
}

/** Suggestions for the empty state of the widget. */
export function starterSuggestions(businessType: string): string[] {
  switch (businessType) {
    case "CLINIC":
      return ["오늘 예약 가능한 시간 있나요?", "보험 적용되나요?", "주차 되나요?"];
    case "ACADEMY":
      return ["수업 시간표 알려줘", "수강료 얼마예요?", "상담 예약하고 싶어요"];
    case "FITNESS":
      return ["PT 체험 가능한가요?", "가격 알려줘", "주차 되나요?"];
    default:
      return ["오늘 예약 가능한 시간 있나요?", "가격 알려줘", "주차 되나요?"];
  }
}

export function weekdayHint(): string {
  return `${weekdayKo(weekdayOfKey(todayKey()))}요일`;
}

export function slotLabel(date: string, slot: string): string {
  return `${formatDateKo(date)} ${slot}`;
}

export function slotTimeKo(date: string, slot: string): string {
  const [h, m] = slot.split(":").map(Number);
  const d = new Date(2026, 0, 1, h, m);
  return formatTimeKo(d);
}
