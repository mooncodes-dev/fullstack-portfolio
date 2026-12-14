"use client";

import { LoaderCircle, Lock, Mail } from "lucide-react";
import { useActionState, useState } from "react";

import { loginAction } from "@/app/actions/session";
import { Button, Input, Label } from "@/components/ui";

export function LoginForm() {
  const [state, formAction, pending] = useActionState(loginAction, null);
  const [email, setEmail] = useState("demo@reserveflow.ai");
  const [password, setPassword] = useState("demo1234");

  return (
    <form action={formAction} className="space-y-4">
      <div>
        <Label htmlFor="email">이메일</Label>
        <div className="relative">
          <Mail size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
          <Input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="pl-9"
            placeholder="you@store.com"
            required
          />
        </div>
      </div>
      <div>
        <div className="flex items-center justify-between">
          <Label htmlFor="password">비밀번호</Label>
          <span className="text-[11px] text-[var(--muted)]">데모: demo1234</span>
        </div>
        <div className="relative">
          <Lock size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="pl-9"
            placeholder="••••••••"
            required
          />
        </div>
      </div>

      {state?.error ? (
        <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-[12.5px] text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
          {state.error}
        </p>
      ) : null}

      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? <LoaderCircle size={16} className="animate-spin" /> : null}
        {pending ? "로그인 중…" : "로그인"}
      </Button>

      <button
        type="button"
        onClick={() => {
          setEmail("demo@reserveflow.ai");
          setPassword("demo1234");
        }}
        className="w-full rounded-lg border border-dashed border-[var(--line-strong)] px-3 py-2 text-[12px] text-[var(--muted)] transition-colors hover:border-[var(--brand)] hover:text-[var(--brand)]"
      >
        데모 계정으로 채우기 — demo@reserveflow.ai / demo1234
      </button>
    </form>
  );
}
