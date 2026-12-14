import Link from "next/link";
import type { ComponentPropsWithoutRef, ReactNode } from "react";

export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "subtle" | "success";
type ButtonSize = "xs" | "sm" | "md" | "lg";

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "bg-[var(--ink)] text-[var(--surface)] hover:bg-[var(--ink-soft)] border border-transparent shadow-[0_1px_2px_rgba(16,24,40,0.12)]",
  secondary: "bg-[var(--surface)] text-[var(--ink)] border border-[var(--line-strong)] hover:bg-[var(--surface-2)]",
  ghost: "bg-transparent text-[var(--ink-soft)] border border-transparent hover:bg-[var(--surface-2)] hover:text-[var(--ink)]",
  danger: "bg-rose-600 text-white border border-transparent hover:bg-rose-700",
  success: "bg-emerald-600 text-white border border-transparent hover:bg-emerald-700",
  subtle: "bg-[var(--brand-soft)] text-[var(--brand-ink)] border border-transparent hover:brightness-[0.97]",
};

const SIZES: Record<ButtonSize, string> = {
  xs: "h-7 px-2.5 text-[12px] rounded-md gap-1",
  sm: "h-8 px-3 text-[13px] rounded-lg gap-1.5",
  md: "h-9.5 px-4 text-[13.5px] rounded-lg gap-2",
  lg: "h-11 px-5 text-[14px] rounded-xl gap-2",
};

const BASE =
  "inline-flex items-center justify-center font-semibold tracking-[-0.01em] transition-all duration-150 disabled:opacity-50 disabled:pointer-events-none select-none whitespace-nowrap";

export function buttonClass(variant: ButtonVariant = "primary", size: ButtonSize = "md", extra?: string) {
  return cn(BASE, VARIANTS[variant], SIZES[size], extra);
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<"button"> & { variant?: ButtonVariant; size?: ButtonSize }) {
  return (
    <button className={buttonClass(variant, size, className)} {...props}>
      {children}
    </button>
  );
}

export function ButtonLink({
  href,
  variant = "primary",
  size = "md",
  className,
  children,
  target,
  prefetch,
}: {
  href: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
  children: ReactNode;
  target?: string;
  prefetch?: boolean;
}) {
  if (href.startsWith("http") || href.startsWith("#")) {
    return (
      <a href={href} target={target} rel={target === "_blank" ? "noreferrer" : undefined} className={buttonClass(variant, size, className)}>
        {children}
      </a>
    );
  }
  return (
    <Link href={href} target={target} prefetch={prefetch} className={buttonClass(variant, size, className)}>
      {children}
    </Link>
  );
}

export function Card({ className, children, ...props }: ComponentPropsWithoutRef<"div">) {
  return (
    <div className={cn("card", className)} {...props}>
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  description,
  action,
  className,
  icon,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
  icon?: ReactNode;
}) {
  return (
    <div className={cn("flex items-start justify-between gap-3 border-b border-[var(--line)] px-5 py-4", className)}>
      <div className="flex items-start gap-3">
        {icon ? <div className="mt-0.5 text-[var(--muted)]">{icon}</div> : null}
        <div>
          <h3 className="text-[14.5px] font-semibold tracking-[-0.02em] text-[var(--ink)]">{title}</h3>
          {description ? <p className="mt-0.5 text-[12.5px] leading-relaxed text-[var(--muted)]">{description}</p> : null}
        </div>
      </div>
      {action ? <div className="flex shrink-0 items-center gap-2">{action}</div> : null}
    </div>
  );
}

type Tone = "neutral" | "info" | "success" | "warning" | "danger" | "brand";

const TONES: Record<Tone, string> = {
  neutral: "bg-[var(--surface-2)] text-[var(--muted)] border-[var(--line)]",
  info: "bg-sky-50 text-sky-700 border-sky-100 dark:bg-sky-500/10 dark:text-sky-300 dark:border-sky-500/20",
  success: "bg-emerald-50 text-emerald-700 border-emerald-100 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/20",
  warning: "bg-amber-50 text-amber-700 border-amber-100 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/20",
  danger: "bg-rose-50 text-rose-700 border-rose-100 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/20",
  brand: "bg-[var(--brand-soft)] text-[var(--brand-ink)] border-transparent",
};

export function Badge({
  children,
  tone = "neutral",
  className,
  dot,
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
  dot?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-1.5 py-0.5 text-[11.5px] font-medium leading-5",
        TONES[tone],
        className,
      )}
    >
      {dot ? <span className={cn("h-1.5 w-1.5 rounded-full", dot)} /> : null}
      {children}
    </span>
  );
}

export function Input({ className, ...props }: ComponentPropsWithoutRef<"input">) {
  return <input className={cn("field", className)} {...props} />;
}

export function Textarea({ className, ...props }: ComponentPropsWithoutRef<"textarea">) {
  return <textarea className={cn("field min-h-[90px] resize-y", className)} {...props} />;
}

export function Select({ className, children, ...props }: ComponentPropsWithoutRef<"select">) {
  return (
    <select className={cn("field appearance-none bg-[length:16px] pr-8", className)} {...props}>
      {children}
    </select>
  );
}

export function Label({ children, htmlFor, className, hint }: { children: ReactNode; htmlFor?: string; className?: string; hint?: string }) {
  return (
    <label htmlFor={htmlFor} className={cn("label", className)}>
      {children}
      {hint ? <span className="ml-1 font-normal text-[var(--muted)]">{hint}</span> : null}
    </label>
  );
}

const AVATAR_COLORS = [
  "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300",
  "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300",
  "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300",
  "bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300",
  "bg-violet-100 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300",
];

export function Avatar({
  name,
  size = 32,
  color,
  className,
}: {
  name: string;
  size?: number;
  color?: string;
  className?: string;
}) {
  const seed = name.split("").reduce((sum, ch) => sum + ch.charCodeAt(0), 0);
  const palette = AVATAR_COLORS[seed % AVATAR_COLORS.length];
  const label = /[가-힣]/.test(name) ? name.slice(-2) : name.slice(0, 2).toUpperCase();
  return (
    <span
      className={cn("inline-flex shrink-0 items-center justify-center rounded-full font-semibold", palette, className)}
      style={{ width: size, height: size, fontSize: Math.max(10, size * 0.34), backgroundColor: color ? `${color}1A` : undefined, color: color ?? undefined }}
      aria-hidden
    >
      {label}
    </span>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-2 px-6 py-12 text-center", className)}>
      {icon ? <div className="mb-1 flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--surface-2)] text-[var(--muted)]">{icon}</div> : null}
      <p className="text-[14px] font-semibold text-[var(--ink)]">{title}</p>
      {description ? <p className="max-w-sm text-[12.5px] leading-relaxed text-[var(--muted)]">{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}

export function Progress({ value, tone = "brand", className }: { value: number; tone?: "brand" | "success" | "warning" | "danger"; className?: string }) {
  const colors = {
    brand: "bg-[var(--brand)]",
    success: "bg-emerald-500",
    warning: "bg-amber-500",
    danger: "bg-rose-500",
  };
  return (
    <div className={cn("h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-2)]", className)}>
      <div className={cn("h-full rounded-full transition-all", colors[tone])} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </div>
  );
}

export function Divider({ label, className }: { label?: string; className?: string }) {
  if (!label) return <div className={cn("h-px w-full bg-[var(--line)]", className)} />;
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <div className="h-px flex-1 bg-[var(--line)]" />
      <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--muted)]">{label}</span>
      <div className="h-px flex-1 bg-[var(--line)]" />
    </div>
  );
}

export function Kpi({
  label,
  value,
  delta,
  hint,
  icon,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  delta?: { value: string; positive: boolean } | null;
  hint?: string;
  icon?: ReactNode;
  tone?: "neutral" | "brand";
}) {
  return (
    <div className="card card-hover p-4">
      <div className="flex items-center justify-between">
        <span className="text-[12.5px] font-medium text-[var(--muted)]">{label}</span>
        {icon ? (
          <span className={cn("flex h-7 w-7 items-center justify-center rounded-lg", tone === "brand" ? "bg-[var(--brand-soft)] text-[var(--brand-ink)]" : "bg-[var(--surface-2)] text-[var(--muted)]")}>
            {icon}
          </span>
        ) : null}
      </div>
      <div className="mt-2 flex items-baseline gap-2">
        <span className="kpi-value text-[var(--ink)]">{value}</span>
        {delta ? (
          <span className={cn("text-[11.5px] font-semibold", delta.positive ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400")}>
            {delta.positive ? "↑" : "↓"} {delta.value}
          </span>
        ) : null}
      </div>
      {hint ? <p className="mt-1 text-[11.5px] text-[var(--muted)]">{hint}</p> : null}
    </div>
  );
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-[13px] font-semibold uppercase tracking-[0.06em] text-[var(--muted)]">{children}</h2>
      {action}
    </div>
  );
}

export function Mono({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("font-mono text-[12px] tracking-tight", className)}>{children}</span>;
}
