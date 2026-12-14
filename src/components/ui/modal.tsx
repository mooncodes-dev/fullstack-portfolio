"use client";

import { X } from "lucide-react";
import { useEffect } from "react";

import { cn } from "@/components/ui";

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  width = "max-w-lg",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  width?: string;
}) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    if (open) {
      document.addEventListener("keydown", onKey);
      document.body.style.overflow = "hidden";
    }
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] flex items-start justify-center overflow-y-auto p-4 py-[8vh]">
      <button type="button" aria-label="닫기" onClick={onClose} className="fixed inset-0 bg-slate-950/45 backdrop-blur-[2px]" />
      <div className={cn("relative w-full overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--elevated)] shadow-2xl shadow-black/20 animate-fade-up", width)}>
        <div className="flex items-start justify-between gap-4 border-b border-[var(--line)] px-5 py-4">
          <div>
            <h2 className="text-[15px] font-bold tracking-[-0.02em] text-[var(--ink)]">{title}</h2>
            {description ? <p className="mt-0.5 text-[12px] text-[var(--muted)]">{description}</p> : null}
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]" aria-label="닫기">
            <X size={17} />
          </button>
        </div>
        <div className="max-h-[calc(100vh-220px)] overflow-y-auto px-5 py-4">{children}</div>
        {footer ? <div className="flex items-center justify-end gap-2 border-t border-[var(--line)] bg-[var(--surface-2)] px-5 py-3">{footer}</div> : null}
      </div>
    </div>
  );
}

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    if (open) document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] flex justify-end">
      <button type="button" aria-label="닫기" onClick={onClose} className="absolute inset-0 bg-slate-950/35 backdrop-blur-[1px]" />
      <div className="relative flex h-full w-full max-w-[440px] flex-col border-l border-[var(--line)] bg-[var(--elevated)] shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-[var(--line)] px-5 py-4">
          <div className="min-w-0">
            <div className="text-[15px] font-bold tracking-[-0.02em] text-[var(--ink)]">{title}</div>
            {subtitle ? <div className="mt-0.5 text-[12px] text-[var(--muted)]">{subtitle}</div> : null}
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]" aria-label="닫기">
            <X size={17} />
          </button>
        </div>
        <div className="scrollbar-thin flex-1 overflow-y-auto px-5 py-4">{children}</div>
        {footer ? <div className="border-t border-[var(--line)] bg-[var(--surface-2)] px-5 py-3">{footer}</div> : null}
      </div>
    </div>
  );
}
