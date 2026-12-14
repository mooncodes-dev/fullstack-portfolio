"use client";

import { LoaderCircle, Save, Tag } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { updateCustomerMemoAction, updateCustomerTagsAction } from "@/app/actions/crm";
import { Button, Input, Label, Textarea } from "@/components/ui";

export function CustomerNotes({ customerId, memo, tags }: { customerId: string; memo: string; tags: string }) {
  const router = useRouter();
  const [memoValue, setMemoValue] = useState(memo);
  const [tagValue, setTagValue] = useState(tags);
  const [pendingMemo, setPendingMemo] = useState(false);
  const [pendingTags, setPendingTags] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  return (
    <div className="space-y-4">
      <div>
        <Label htmlFor="customer-memo" hint="시술 이력 · 알레르기 · 선호 스타일">
          고객 메모
        </Label>
        <Textarea id="customer-memo" value={memoValue} onChange={(event) => setMemoValue(event.target.value)} placeholder="예: 두피 민감, 향료 없는 제품. 앞머리는 짧게 선호." className="min-h-[96px] text-[12.5px]" />
        <Button
          size="sm"
          variant="secondary"
          className="mt-2"
          disabled={pendingMemo || memoValue === memo}
          onClick={async () => {
            setPendingMemo(true);
            const result = await updateCustomerMemoAction(customerId, memoValue);
            setPendingMemo(false);
            setMessage({ tone: result.ok ? "ok" : "error", text: result.ok ? result.message ?? "저장했습니다." : result.error ?? "저장하지 못했습니다." });
            if (result.ok) router.refresh();
          }}
        >
          {pendingMemo ? <LoaderCircle size={13} className="animate-spin" /> : <Save size={13} />} 메모 저장
        </Button>
      </div>

      <div>
        <Label htmlFor="customer-tags" hint="쉼표로 구분">
          태그
        </Label>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Tag size={13} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
            <Input id="customer-tags" value={tagValue} onChange={(event) => setTagValue(event.target.value)} className="pl-8 text-[12.5px]" placeholder="VIP, 단골, 민감피부" />
          </div>
          <Button
            size="sm"
            variant="secondary"
            disabled={pendingTags || tagValue === tags}
            onClick={async () => {
              setPendingTags(true);
              const result = await updateCustomerTagsAction(customerId, tagValue);
              setPendingTags(false);
              setMessage({ tone: result.ok ? "ok" : "error", text: result.ok ? result.message ?? "저장했습니다." : result.error ?? "저장하지 못했습니다." });
              if (result.ok) router.refresh();
            }}
          >
            {pendingTags ? <LoaderCircle size={13} className="animate-spin" /> : null} 저장
          </Button>
        </div>
      </div>

      {message ? (
        <p className={`text-[11.5px] ${message.tone === "ok" ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600"}`}>&rsaquo; {message.text}</p>
      ) : null}
    </div>
  );
}
