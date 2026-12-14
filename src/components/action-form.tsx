"use client";

import { Check, LoaderCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, cn } from "@/components/ui";

type Result = { ok: boolean; error?: string; message?: string };

export function ActionForm({
  action,
  children,
  submitLabel = "저장",
  className,
  footerClassName,
  variant = "primary",
  compact = false,
  confirmText,
}: {
  action: (formData: FormData) => Promise<Result>;
  children: React.ReactNode;
  submitLabel?: string;
  className?: string;
  footerClassName?: string;
  variant?: "primary" | "secondary" | "danger" | "success";
  compact?: boolean;
  confirmText?: string;
}) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<Result | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (confirmText && !window.confirm(confirmText)) return;
    const form = event.currentTarget;
    const formData = new FormData(form);
    setPending(true);
    setResult(null);
    try {
      const response = await action(formData);
      setResult(response);
      if (response.ok) {
        form.querySelectorAll<HTMLInputElement>("input[data-clear-on-success]").forEach((input) => {
          input.value = "";
        });
        router.refresh();
      }
    } catch {
      setResult({ ok: false, error: "처리 중 오류가 발생했습니다." });
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className={className}>
      {children}
      <div className={cn("mt-4 flex flex-wrap items-center gap-3", footerClassName)}>
        <Button type="submit" size={compact ? "sm" : "md"} variant={variant} disabled={pending}>
          {pending ? <LoaderCircle size={14} className="animate-spin" /> : <Check size={14} />}
          {pending ? "저장 중…" : submitLabel}
        </Button>
        {result ? (
          <p className={cn("text-[11.5px]", result.ok ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600")}>
            {result.ok ? result.message ?? "저장했습니다." : result.error ?? "저장하지 못했습니다."}
          </p>
        ) : null}
      </div>
    </form>
  );
}
