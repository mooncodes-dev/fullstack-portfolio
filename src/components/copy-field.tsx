"use client";

import { Check, Code, Copy } from "lucide-react";
import { useState } from "react";

export function CopyField({ value, label, multiline = false }: { value: string; label?: string; multiline?: boolean }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div>
      {label ? <p className="label">{label}</p> : null}
      <div className="relative">
        <pre className={`field overflow-x-auto whitespace-pre-wrap break-all pr-16 font-mono text-[11.5px] leading-relaxed ${multiline ? "min-h-[110px]" : ""}`}>{value}</pre>
        <button
          type="button"
          onClick={copy}
          className="absolute right-2 top-2 inline-flex h-6 items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--surface)] px-1.5 text-[10.5px] font-medium text-[var(--ink-soft)] hover:border-[var(--line-strong)]"
        >
          {copied ? <Check size={11} className="text-emerald-600" /> : <Copy size={11} />}
          {copied ? "복사됨" : "복사"}
        </button>
      </div>
      {multiline ? null : <p className="sr-only">복사 가능한 값</p>}
    </div>
  );
}

export function EmbedCode({ url, storeName }: { url: string; storeName: string }) {
  const iframe = `<iframe src="${url}" width="100%" height="760" style="border:0;border-radius:16px;max-width:520px" title="${storeName} 예약" loading="lazy"></iframe>`;
  const script = `<!-- 예약 버튼 + 모달 -->
<button onclick="window.open('${url}','rfBooking','width=520,height=800')">${storeName} 예약하기</button>`;

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-[var(--line)] bg-[var(--surface-2)] px-3 py-2 text-[11.5px] leading-relaxed text-[var(--muted)]">
        <p className="inline-flex items-center gap-1 font-medium text-[var(--ink-soft)]">
          <Code size={12} /> 사용법
        </p>
        <p className="mt-1">홈페이지·블로그 편집 화면에서 HTML 모드로 전환한 뒤 아래 코드를 붙여넣으면 끝입니다. iframe은 모바일에서도 100% 폭으로 늘어납니다.</p>
      </div>
      <CopyField label="iframe 위젯 (권장)" value={iframe} multiline />
      <CopyField label="버튼 + 팝업" value={script} multiline />
      <CopyField label="예약 페이지 직접 링크" value={url} />
    </div>
  );
}
