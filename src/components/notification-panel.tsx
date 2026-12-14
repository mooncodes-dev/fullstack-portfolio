"use client";

import { BellRing, LoaderCircle, Play, Plus, Save, Send, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { createRuleAction, deleteRuleAction, runReminderJobAction, saveRuleAction, sendTestMessageAction, toggleRuleAction } from "@/app/actions/notifications";
import { Badge, Button, Card, CardHeader, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { NOTIFICATION_KIND_LABELS } from "@/lib/constants";

type Rule = {
  id: string;
  kind: string;
  channel: string;
  offsetMinutes: number;
  template: string;
  enabled: boolean;
};

export function NotificationPanel({ rules }: { rules: Rule[] }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [drafts, setDrafts] = useState<Record<string, { template: string; channel: string; offsetMinutes: number }>>(
    Object.fromEntries(rules.map((rule) => [rule.id, { template: rule.template, channel: rule.channel, offsetMinutes: rule.offsetMinutes }])),
  );

  function notify(tone: "ok" | "error", text: string) {
    setMessage({ tone, text });
    setTimeout(() => setMessage(null), 4000);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[16px] font-bold tracking-[-0.02em] text-[var(--ink)]">자동 발송 규칙</h2>
          <p className="text-[12px] text-[var(--muted)]">예약 확정 · D-1 · 2시간 전 리마인더를 알림톡으로 자동 발송합니다.</p>
        </div>
        <Button
          size="sm"
          variant="secondary"
          disabled={busy === "job"}
          onClick={async () => {
            setBusy("job");
            const result = await runReminderJobAction();
            setBusy(null);
            notify(result.ok ? "ok" : "error", result.message ?? result.error ?? "실행했습니다.");
            router.refresh();
          }}
        >
          {busy === "job" ? <LoaderCircle size={13} className="animate-spin" /> : <Play size={13} />} 지금 점검 실행
        </Button>
      </div>

      {message ? (
        <div
          className={cn(
            "rounded-lg border px-3 py-2 text-[12px]",
            message.tone === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300"
              : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300",
          )}
        >
          {message.text}
        </div>
      ) : null}

      <div className="grid gap-3 lg:grid-cols-2">
        {rules.map((rule) => {
          const draft = drafts[rule.id] ?? { template: rule.template, channel: rule.channel, offsetMinutes: rule.offsetMinutes };
          return (
            <Card key={rule.id} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-1.5">
                    <p className="text-[13px] font-semibold text-[var(--ink)]">{NOTIFICATION_KIND_LABELS[rule.kind] ?? rule.kind}</p>
                    <Badge tone={rule.enabled ? "success" : "neutral"} dot={rule.enabled ? "bg-emerald-500" : "bg-slate-400"}>
                      {rule.enabled ? "사용 중" : "중지"}
                    </Badge>
                  </div>
                  <p className="mt-0.5 text-[11px] text-[var(--muted)]">
                    {rule.channel === "ALIMTALK" ? "카카오 알림톡" : "SMS"} ·{" "}
                    {rule.kind === "D1" ? "D-1 (24시간 전)" : rule.offsetMinutes > 0 ? `${rule.offsetMinutes}분 전` : "즉시"}
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={async () => {
                      setBusy(`toggle-${rule.id}`);
                      await toggleRuleAction(rule.id, !rule.enabled);
                      setBusy(null);
                      router.refresh();
                    }}
                    className={cn("relative h-5 w-9 rounded-full transition-colors", rule.enabled ? "bg-emerald-500" : "bg-[var(--line-strong)]")}
                    aria-label="규칙 켜기/끄기"
                  >
                    <span className={cn("absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all", rule.enabled ? "left-4.5" : "left-0.5")} />
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteRuleAction(rule.id);
                      router.refresh();
                    }}
                    className="rounded p-1 text-[var(--muted)] hover:text-rose-600"
                    aria-label="규칙 삭제"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>

              <form
                action={async (formData) => {
                  setBusy(`save-${rule.id}`);
                  const result = await saveRuleAction(formData);
                  setBusy(null);
                  notify(result.ok ? "ok" : "error", result.message ?? result.error ?? "");
                  router.refresh();
                }}
                className="mt-3 space-y-2"
              >
                <input type="hidden" name="id" value={rule.id} />
                <div className="grid grid-cols-[1fr_120px] gap-2">
                  <Select name="channel" defaultValue={rule.channel} value={draft.channel} onChange={(event) => setDrafts({ ...drafts, [rule.id]: { ...draft, channel: event.target.value } })} className="h-8 text-[12px]">
                    <option value="ALIMTALK">카카오 알림톡</option>
                    <option value="SMS">SMS</option>
                  </Select>
                  <Input
                    name="offsetMinutes"
                    type="number"
                    min={0}
                    value={draft.offsetMinutes}
                    onChange={(event) => setDrafts({ ...drafts, [rule.id]: { ...draft, offsetMinutes: Number(event.target.value) } })}
                    className="h-8 text-[12px]"
                    aria-label="발송 시점(분)"
                    disabled={rule.kind === "D1"}
                  />
                </div>
                <Textarea
                  name="template"
                  value={draft.template}
                  onChange={(event) => setDrafts({ ...drafts, [rule.id]: { ...draft, template: event.target.value } })}
                  className="min-h-[92px] font-mono text-[11px] leading-relaxed"
                />
                <div className="flex items-center justify-between">
                  <p className="text-[10px] text-[var(--muted)]">변수: {"{{매장명}} {{고객명}} {{서비스}} {{담당자}} {{날짜}} {{시간}} {{예약번호}}"}</p>
                  <Button type="submit" size="xs" variant="secondary" disabled={busy === `save-${rule.id}`}>
                    {busy === `save-${rule.id}` ? <LoaderCircle size={11} className="animate-spin" /> : <Save size={11} />} 저장
                  </Button>
                </div>
              </form>
            </Card>
          );
        })}
      </div>

      <div className="grid gap-3 lg:grid-cols-2">
        <Card>
          <CardHeader title="규칙 추가" description="재방문 케어 등 맞춤 자동 발송" icon={<Plus size={15} />} />
          <form
            action={async (formData) => {
              setBusy("create");
              const result = await createRuleAction(formData);
              setBusy(null);
              notify(result.ok ? "ok" : "error", result.message ?? result.error ?? "");
              router.refresh();
            }}
            className="space-y-2 p-4"
          >
            <div className="grid grid-cols-2 gap-2">
              <div>
                <Label>종류</Label>
                <Select name="kind" defaultValue="CARE" className="h-8 text-[12px]">
                  <option value="CARE">재방문 케어</option>
                  <option value="CONFIRM">예약 확정</option>
                  <option value="REMINDER">리마인더</option>
                </Select>
              </div>
              <div>
                <Label>채널</Label>
                <Select name="channel" defaultValue="ALIMTALK" className="h-8 text-[12px]">
                  <option value="ALIMTALK">카카오 알림톡</option>
                  <option value="SMS">SMS</option>
                </Select>
              </div>
            </div>
            <div>
              <Label hint="분 단위">발송 시점</Label>
              <Input name="offsetMinutes" type="number" defaultValue={0} min={0} className="h-8 text-[12px]" />
            </div>
            <div>
              <Label>템플릿</Label>
              <Textarea name="template" placeholder="[{{매장명}}] {{고객명}}님, 재방문을 기다리고 있어요." className="min-h-[70px] text-[11.5px]" />
            </div>
            <Button type="submit" size="sm" disabled={busy === "create"}>
              {busy === "create" ? <LoaderCircle size={13} className="animate-spin" /> : <Plus size={13} />} 규칙 추가
            </Button>
          </form>
        </Card>

        <Card>
          <CardHeader title="테스트 발송" description="실제 번호로 시뮬레이션 발송" icon={<Send size={15} />} />
          <form
            action={async (formData) => {
              setBusy("test");
              const result = await sendTestMessageAction(formData);
              setBusy(null);
              notify(result.ok ? "ok" : "error", result.message ?? result.error ?? "");
              router.refresh();
            }}
            className="space-y-2 p-4"
          >
            <div className="grid grid-cols-2 gap-2">
              <div>
                <Label>받는 번호</Label>
                <Input name="phone" placeholder="010-1234-5678" className="h-8 text-[12px]" />
              </div>
              <div>
                <Label>이름</Label>
                <Input name="name" placeholder="홍길동" className="h-8 text-[12px]" />
              </div>
            </div>
            <div>
              <Label>채널</Label>
              <Select name="channel" defaultValue="ALIMTALK" className="h-8 text-[12px]">
                <option value="ALIMTALK">카카오 알림톡</option>
                <option value="SMS">SMS</option>
              </Select>
            </div>
            <div>
              <Label>내용</Label>
              <Textarea name="template" defaultValue="[{{매장명}}] {{고객명}}님, 예약 안내 테스트 발송입니다." className="min-h-[70px] text-[11.5px]" />
            </div>
            <Button type="submit" size="sm" variant="secondary" disabled={busy === "test"}>
              {busy === "test" ? <LoaderCircle size={13} className="animate-spin" /> : <BellRing size={13} />} 테스트 발송
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
