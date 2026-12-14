"use client";

import { Building2, LoaderCircle } from "lucide-react";
import { useActionState, useState } from "react";

import { signupAction, type SignupState } from "@/app/actions/tenant";
import { Button, Input, Label, cn } from "@/components/ui";
import { BUSINESS_TYPES } from "@/lib/constants";

export function SignupForm() {
  const [state, formAction, pending] = useActionState<SignupState, FormData>(signupAction, null);
  const [businessType, setBusinessType] = useState("BEAUTY");

  return (
    <form action={formAction} className="space-y-5">
      <input type="hidden" name="businessType" value={businessType} />

      <div>
        <Label>업종</Label>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {BUSINESS_TYPES.map((type) => (
            <button
              type="button"
              key={type.value}
              onClick={() => setBusinessType(type.value)}
              className={cn(
                "rounded-xl border px-3 py-2.5 text-left transition-all",
                businessType === type.value
                  ? "border-[var(--brand)] bg-[var(--brand-soft)] ring-2 ring-[var(--brand)]/15"
                  : "border-[var(--line)] bg-[var(--surface)] hover:border-[var(--line-strong)]",
              )}
            >
              <span className="block text-[12.5px] font-semibold text-[var(--ink)]">{type.label}</span>
              <span className="mt-0.5 block text-[11px] text-[var(--muted)]">{type.description}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <Label htmlFor="storeName">매장 이름</Label>
          <div className="relative">
            <Building2 size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
            <Input id="storeName" name="storeName" className="pl-9" placeholder="살롱 뮤즈 방배점" required />
          </div>
        </div>
        <div>
          <Label htmlFor="phone">매장 연락처</Label>
          <Input id="phone" name="phone" placeholder="02-555-1234" required />
        </div>
      </div>

      <div>
        <Label htmlFor="address">주소</Label>
        <Input id="address" name="address" placeholder="서울 서초구 방배로 123 2층" required />
      </div>

      <div className="h-px bg-[var(--line)]" />

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <Label htmlFor="ownerName">대표자 이름</Label>
          <Input id="ownerName" name="ownerName" placeholder="홍길동" required />
        </div>
        <div>
          <Label htmlFor="email">이메일</Label>
          <Input id="email" name="email" type="email" autoComplete="email" placeholder="owner@store.com" required />
        </div>
      </div>

      <div>
        <Label htmlFor="password" hint="8자 이상">
          비밀번호
        </Label>
        <Input id="password" name="password" type="password" autoComplete="new-password" placeholder="••••••••" required />
      </div>

      {state?.error ? (
        <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-[12.5px] text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
          {state.error}
        </p>
      ) : null}

      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? <LoaderCircle size={16} className="animate-spin" /> : null}
        {pending ? "매장 생성 중…" : "무료로 매장 만들기"}
      </Button>

      <p className="text-center text-[11px] leading-relaxed text-[var(--muted)]">
        카드 등록 없이 14일 체험 · 업종별 서비스·영업시간·FAQ가 자동 세팅됩니다.
        <br />
        생성 즉시 고객 예약 페이지 주소가 발급됩니다.
      </p>
    </form>
  );
}
