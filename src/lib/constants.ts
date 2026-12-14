export const BOOKING_STATUSES = ["PENDING", "CONFIRMED", "COMPLETED", "CANCELLED", "NO_SHOW"] as const;
export type BookingStatus = (typeof BOOKING_STATUSES)[number];

export const BOOKING_STATUS_META: Record<
  BookingStatus,
  { label: string; tone: "neutral" | "info" | "success" | "warning" | "danger"; dot: string }
> = {
  PENDING: { label: "확정 대기", tone: "warning", dot: "bg-amber-500" },
  CONFIRMED: { label: "예약 확정", tone: "info", dot: "bg-indigo-500" },
  COMPLETED: { label: "방문 완료", tone: "success", dot: "bg-emerald-500" },
  CANCELLED: { label: "취소", tone: "neutral", dot: "bg-slate-400" },
  NO_SHOW: { label: "노쇼", tone: "danger", dot: "bg-rose-500" },
};

export const LEAD_STAGES = ["NEW", "CONFIRMED", "VISITED", "CHURNED", "CARE"] as const;
export type LeadStage = (typeof LEAD_STAGES)[number];

export const LEAD_STAGE_META: Record<
  LeadStage,
  { label: string; description: string; accent: string; tone: "info" | "success" | "danger" | "neutral" | "warning" }
> = {
  NEW: {
    label: "신규 문의",
    description: "상담·예약 전환 대기",
    accent: "bg-indigo-500",
    tone: "info",
  },
  CONFIRMED: {
    label: "예약 확정",
    description: "방문 확정 고객",
    accent: "bg-sky-500",
    tone: "info",
  },
  VISITED: {
    label: "방문 완료",
    description: "시술 완료 · 결제됨",
    accent: "bg-emerald-500",
    tone: "success",
  },
  CHURNED: {
    label: "노쇼 / 취소",
    description: "재접촉이 필요한 리드",
    accent: "bg-rose-500",
    tone: "danger",
  },
  CARE: {
    label: "재방문 케어",
    description: "주기 경과 · 리콜 대상",
    accent: "bg-amber-500",
    tone: "warning",
  },
};

export const CHANNEL_LABELS: Record<string, string> = {
  PORTAL: "예약 포털",
  WIDGET: "임베드 위젯",
  PHONE: "전화 접수",
  WALK_IN: "현장 방문",
  ADMIN: "매장 등록",
  REFERRAL: "소개",
};

export const BUSINESS_TYPES = [
  {
    value: "BEAUTY",
    label: "뷰티 · 미용실",
    description: "헤어·네일·피부·왁싱",
    template: "헤어 살롱",
  },
  {
    value: "CLINIC",
    label: "병·의원 · 치과",
    description: "피부과·한의원·치과·검진",
    template: "치과 · 의원",
  },
  {
    value: "STUDIO",
    label: "스튜디오 · 사진",
    description: "사진·필라테스·요가 스튜디오",
    template: "촬영 스튜디오",
  },
  {
    value: "ACADEMY",
    label: "학원 · 교습소",
    description: "상담·레슨·클래스 예약",
    template: "교습소",
  },
  {
    value: "FITNESS",
    label: "피트니스 · PT",
    description: "PT·골프·필라테스 레슨",
    template: "PT 샵",
  },
] as const;

export const BUSINESS_TYPE_LABELS: Record<string, string> = {
  BEAUTY: "뷰티",
  CLINIC: "의료",
  STUDIO: "스튜디오",
  ACADEMY: "교육",
  FITNESS: "피트니스",
};

export const ROLE_LABELS: Record<string, string> = {
  OWNER: "대표",
  MANAGER: "매니저",
  STAFF: "담당자",
};

export const PAYMENT_METHODS = [
  { value: "CARD", label: "신용 · 체크카드" },
  { value: "KAKAO_PAY", label: "카카오페이" },
  { value: "NAVER_PAY", label: "네이버페이" },
  { value: "TRANSFER", label: "계좌이체" },
] as const;

export const NOTIFICATION_KIND_LABELS: Record<string, string> = {
  D1: "D-1 예약 안내",
  REMINDER: "당일 리마인더",
  CONFIRM: "예약 확정 안내",
  CARE: "재방문 케어",
  CUSTOM: "수동 발송",
};

export const FAQ_CATEGORIES = [
  { value: "GENERAL", label: "일반" },
  { value: "PRICE", label: "가격" },
  { value: "LOCATION", label: "위치 · 주차" },
  { value: "POLICY", label: "예약 정책" },
  { value: "PREP", label: "방문 전 준비" },
  { value: "AFTERCARE", label: "시술 후 관리" },
] as const;
