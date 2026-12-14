"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

type Mode = "light" | "dark" | "system";

function apply(mode: Mode) {
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const dark = mode === "dark" || (mode === "system" && prefersDark);
  document.documentElement.classList.toggle("dark", dark);
  localStorage.setItem("rf-theme", mode);
}

export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const [mode, setMode] = useState<Mode>("light");

  useEffect(() => {
    const stored = (localStorage.getItem("rf-theme") as Mode | null) ?? "light";
    setMode(stored);
    apply(stored);
  }, []);

  function cycle() {
    const next: Mode = mode === "light" ? "dark" : mode === "dark" ? "system" : "light";
    setMode(next);
    apply(next);
  }

  const Icon = mode === "dark" ? Moon : mode === "system" ? Monitor : Sun;

  return (
    <button
      type="button"
      onClick={cycle}
      title={`테마: ${mode === "light" ? "라이트" : mode === "dark" ? "다크" : "시스템"} (클릭하여 변경)`}
      aria-label="테마 변경"
      className={compact ? "btn-icon" : "inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--surface)] text-[var(--muted)] transition-colors hover:text-[var(--ink)]"}
    >
      <Icon size={16} strokeWidth={1.8} />
    </button>
  );
}
