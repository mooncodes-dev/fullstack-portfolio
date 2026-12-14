/** Mock payment gateway — deterministic validation, realistic receipts. */

export type PaymentInput = {
  method: "CARD" | "KAKAO_PAY" | "NAVER_PAY" | "TRANSFER";
  cardNumber?: string;
  expiry?: string; // MM/YY
  cvc?: string;
  holder?: string;
  amount: number;
};

export type PaymentResult = { ok: true; last4: string; receiptNo: string; approvedAt: Date } | { ok: false; error: string };

export function luhnCheck(cardNumber: string): boolean {
  const digits = cardNumber.replace(/\D/g, "");
  if (digits.length < 13 || digits.length > 19) return false;
  let sum = 0;
  let double = false;
  for (let i = digits.length - 1; i >= 0; i -= 1) {
    let digit = Number(digits[i]);
    if (double) {
      digit *= 2;
      if (digit > 9) digit -= 9;
    }
    sum += digit;
    double = !double;
  }
  return sum % 10 === 0;
}

function expiryValid(expiry?: string): boolean {
  if (!expiry) return false;
  const match = expiry.match(/^(\d{2})\s*\/\s*(\d{2})$/);
  if (!match) return false;
  const month = Number(match[1]);
  const year = 2000 + Number(match[2]);
  if (month < 1 || month > 12) return false;
  const end = new Date(year, month, 1);
  return end.getTime() > Date.now();
}

export function receiptNumber(prefix = "RF"): string {
  const now = new Date();
  const stamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}`;
  const random = Math.floor(Math.random() * 900000 + 100000);
  return `${prefix}-${stamp}-${random}`;
}

export function processMockPayment(input: PaymentInput): PaymentResult {
  if (input.amount <= 0) return { ok: false, error: "결제 금액이 올바르지 않습니다." };

  if (input.method === "CARD") {
    const digits = (input.cardNumber ?? "").replace(/\D/g, "");
    if (!luhnCheck(digits)) return { ok: false, error: "카드 번호를 확인해 주세요." };
    if (!expiryValid(input.expiry)) return { ok: false, error: "유효기간(MM/YY)을 확인해 주세요." };
    if (!/^\d{3,4}$/.test(input.cvc ?? "")) return { ok: false, error: "CVC 3~4자리를 입력해 주세요." };
    if ((input.holder ?? "").trim().length < 2) return { ok: false, error: "카드 소유자 이름을 입력해 주세요." };
    return { ok: true, last4: digits.slice(-4), receiptNo: receiptNumber("RF"), approvedAt: new Date() };
  }

  // 간편결제 · 계좌이체 mock: instant approval, no card details needed.
  return { ok: true, last4: "0000", receiptNo: receiptNumber(input.method === "TRANSFER" ? "TR" : "PP"), approvedAt: new Date() };
}

export function formatCardNumber(value: string): string {
  const digits = value.replace(/\D/g, "").slice(0, 16);
  return digits.replace(/(\d{4})(?=\d)/g, "$1 ").trim();
}
