"use client";

import { CalendarClock, GripVertical, LoaderCircle, Plus, Search, UserPlus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { addLeadNoteAction, createLeadAction, moveLeadAction, updateLeadAction } from "@/app/actions/crm";
import { Drawer, Modal } from "@/components/ui/modal";
import { Avatar, Badge, Button, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { CHANNEL_LABELS, LEAD_STAGES, LEAD_STAGE_META, type LeadStage } from "@/lib/constants";
import { formatCurrency, formatPhone, relativeTimeKo } from "@/lib/format";
import { formatDateKo, formatTime } from "@/lib/time";

export type CrmLead = {
  id: string;
  name: string;
  phone: string;
  stage: string;
  source: string;
  value: number;
  note: string | null;
  nextActionAt: string | null;
  lastContactAt: string | null;
  updatedAt: string;
  customerId: string | null;
  visitCount: number;
  totalSpent: number;
  interestName: string | null;
  interestId: string | null;
  ownerId: string | null;
  ownerName: string | null;
  ownerColor: string | null;
  lastActivity: string | null;
  activityCount: number;
};

type Props = {
  initialLeads: CrmLead[];
  staff: { id: string; name: string; color: string }[];
  services: { id: string; name: string; price: number }[];
  stageFilter: string | null;
  autoOpenNew: boolean;
  currentUserName: string;
};

const STAGE_ORDER = LEAD_STAGES as readonly LeadStage[];

export function CrmBoard({ initialLeads, staff, services, stageFilter, autoOpenNew, currentUserName }: Props) {
  const router = useRouter();
  const [leads, setLeads] = useState(initialLeads);
  const [query, setQuery] = useState("");
  const [ownerFilter, setOwnerFilter] = useState("all");
  const [onlyMine, setOnlyMine] = useState(false);
  const [dragId, setDragId] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState<string | null>(null);
  const [selected, setSelected] = useState<CrmLead | null>(null);
  const [showNew, setShowNew] = useState(autoOpenNew);
  const [toast, setToast] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return leads.filter((lead) => {
      if (ownerFilter !== "all" && lead.ownerId !== ownerFilter) return false;
      if (onlyMine && lead.ownerName !== currentUserName) return false;
      if (q && !`${lead.name} ${lead.phone} ${lead.interestName ?? ""} ${lead.note ?? ""}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [leads, query, ownerFilter, onlyMine, currentUserName]);

  const byStage = (stage: LeadStage) => filtered.filter((lead) => lead.stage === stage);

  function notify(tone: "ok" | "error", text: string) {
    setToast({ tone, text });
    setTimeout(() => setToast(null), 3500);
  }

  async function move(leadId: string, stage: LeadStage) {
    const lead = leads.find((item) => item.id === leadId);
    if (!lead || lead.stage === stage) return;
    const previous = leads;
    setLeads((current) => current.map((item) => (item.id === leadId ? { ...item, stage, updatedAt: new Date().toISOString() } : item)));
    const result = await moveLeadAction(leadId, stage);
    if (!result.ok) {
      setLeads(previous);
      notify("error", result.error ?? "이동하지 못했습니다.");
      return;
    }
    notify("ok", `${lead.name} 님을 '${LEAD_STAGE_META[stage].label}'(으)로 이동했습니다.`);
    router.refresh();
  }

  const totalValue = filtered.reduce((sum, lead) => sum + lead.value, 0);
  const activeStages = stageFilter ? STAGE_ORDER.filter((stage) => stage === stageFilter) : STAGE_ORDER;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-bold tracking-[-0.03em] text-[var(--ink)]">CRM 파이프라인</h1>
          <p className="mt-0.5 text-[12.5px] text-[var(--muted)]">
            리드 {filtered.length}건 · 예상 매출 {formatCurrency(totalValue)} · 카드를 드래그해 단계를 이동하세요
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
            <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="이름 · 연락처 검색" className="h-8 w-[190px] pl-7 text-[12px]" />
          </div>
          <Select value={ownerFilter} onChange={(event) => setOwnerFilter(event.target.value)} className="h-8 w-auto py-0 text-[12px]">
            <option value="all">담당자 전체</option>
            {staff.map((member) => (
              <option key={member.id} value={member.id}>
                {member.name}
              </option>
            ))}
          </Select>
          <button type="button" onClick={() => setOnlyMine((value) => !value)} className={cn("chip h-8", onlyMine && "chip-active")}>
            내 담당만
          </button>
          <Button size="sm" onClick={() => setShowNew(true)}>
            <Plus size={14} /> 리드 추가
          </Button>
        </div>
      </div>

      {toast ? (
        <div
          className={cn(
            "rounded-lg border px-3 py-2 text-[12.5px]",
            toast.tone === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300"
              : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300",
          )}
        >
          {toast.text}
        </div>
      ) : null}

      <div className="scrollbar-thin -mx-1 flex min-w-full gap-2.5 overflow-x-auto px-1 pb-2">
        {activeStages.map((stage) => {
          const meta = LEAD_STAGE_META[stage];
          const columnLeads = byStage(stage);
          const columnValue = columnLeads.reduce((sum, lead) => sum + lead.value, 0);
          return (
            <div
              key={stage}
              onDragOver={(event) => {
                event.preventDefault();
                setDragOver(stage);
              }}
              onDragLeave={() => setDragOver((current) => (current === stage ? null : current))}
              onDrop={(event) => {
                event.preventDefault();
                const leadId = event.dataTransfer.getData("text/plain") || dragId;
                setDragOver(null);
                setDragId(null);
                if (leadId) void move(leadId, stage);
              }}
              className={cn(
                "flex min-w-[212px] flex-1 flex-col rounded-xl border border-[var(--line)] bg-[var(--surface-2)] p-2 transition-colors",
                dragOver === stage && "border-[var(--brand)] bg-[var(--brand-soft)]",
              )}
            >
              <div className="mb-2 flex items-center justify-between px-1">
                <div className="flex items-center gap-1.5">
                  <span className={cn("h-2 w-2 rounded-full", meta.accent)} />
                  <span className="text-[12.5px] font-semibold text-[var(--ink)]">{meta.label}</span>
                  <span className="rounded bg-[var(--surface)] px-1.5 text-[10.5px] font-medium text-[var(--muted)]">{columnLeads.length}</span>
                </div>
                <span className="text-[10px] tabular-nums text-[var(--muted)]">{columnValue > 0 ? formatCurrency(columnValue) : ""}</span>
              </div>

              <div className="scrollbar-thin max-h-[calc(100vh-300px)] min-h-[120px] space-y-2 overflow-y-auto pr-0.5">
                {columnLeads.map((lead) => {
                  const overdue = lead.nextActionAt ? new Date(lead.nextActionAt) < new Date() : false;
                  return (
                    <article
                      key={lead.id}
                      draggable
                      onDragStart={(event) => {
                        setDragId(lead.id);
                        event.dataTransfer.setData("text/plain", lead.id);
                        event.dataTransfer.effectAllowed = "move";
                      }}
                      onDragEnd={() => setDragId(null)}
                      onClick={() => setSelected(lead)}
                      className={cn(
                        "group cursor-pointer rounded-lg border border-[var(--line)] bg-[var(--surface)] p-2.5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] transition-all hover:border-[var(--line-strong)] hover:shadow-md",
                        dragId === lead.id && "opacity-40",
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-[12.5px] font-semibold text-[var(--ink)]">
                            {lead.name}
                            {lead.visitCount >= 5 ? <span className="ml-1 text-[9.5px] font-medium text-amber-600">단골</span> : null}
                          </p>
                          <p className="text-[10.5px] text-[var(--muted)]">{formatPhone(lead.phone)}</p>
                        </div>
                        {lead.ownerName ? <Avatar name={lead.ownerName} size={22} color={lead.ownerColor ?? undefined} /> : <span className="text-[9.5px] text-[var(--muted)]">미배정</span>}
                      </div>

                      {lead.interestName ? (
                        <p className="mt-1.5 inline-flex items-center gap-1 rounded bg-[var(--surface-2)] px-1.5 py-0.5 text-[10px] text-[var(--ink-soft)]">{lead.interestName}</p>
                      ) : null}

                      <div className="mt-1.5 flex items-center justify-between gap-2">
                        <span className="text-[11px] font-semibold tabular-nums text-[var(--ink)]">{lead.value > 0 ? formatCurrency(lead.value) : "금액 미정"}</span>
                        <span className="text-[9.5px] text-[var(--muted)]">{CHANNEL_LABELS[lead.source] ?? lead.source}</span>
                      </div>

                      {lead.nextActionAt ? (
                        <p className={cn("mt-1.5 flex items-center gap-1 text-[10px]", overdue ? "text-rose-600 dark:text-rose-400" : "text-[var(--muted)]")}>
                          <CalendarClock size={10} />
                          {overdue ? "기한 지남 · " : "다음 "}
                          {formatDateKo(new Date(lead.nextActionAt))} {formatTime(new Date(lead.nextActionAt))}
                        </p>
                      ) : lead.lastActivity ? (
                        <p className="mt-1.5 truncate text-[10px] text-[var(--muted)]">{lead.lastActivity}</p>
                      ) : null}
                    </article>
                  );
                })}
                {columnLeads.length === 0 ? (
                  <div className="flex h-[110px] items-center justify-center rounded-lg border border-dashed border-[var(--line-strong)] text-[11px] text-[var(--muted)]">
                    카드를 여기로 드래그
                  </div>
                ) : null}
              </div>
            </div>
          );
        })}
      </div>

      <Drawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.name ?? ""}
        subtitle={selected ? `${formatPhone(selected.phone)} · ${CHANNEL_LABELS[selected.source] ?? selected.source}` : undefined}
        footer={
          selected ? (
            <div className="flex flex-wrap gap-1.5">
              {STAGE_ORDER.map((stage) => (
                <button
                  key={stage}
                  type="button"
                  onClick={async () => {
                    await move(selected.id, stage);
                    setSelected({ ...selected, stage });
                    router.refresh();
                  }}
                  className={cn("chip", selected.stage === stage && "chip-active")}
                >
                  {LEAD_STAGE_META[stage].label}
                </button>
              ))}
            </div>
          ) : null
        }
      >
        {selected ? (
          <LeadDetail
            lead={selected}
            staff={staff}
            onUpdated={(message) => {
              notify("ok", message);
              router.refresh();
            }}
            onError={(message) => notify("error", message)}
          />
        ) : null}
      </Drawer>

      <NewLeadModal
        open={showNew}
        onClose={() => setShowNew(false)}
        staff={staff}
        services={services}
        onDone={(message) => {
          setShowNew(false);
          notify("ok", message);
          router.refresh();
        }}
        onError={(message) => notify("error", message)}
      />
    </div>
  );
}

function LeadDetail({
  lead,
  staff,
  onUpdated,
  onError,
}: {
  lead: CrmLead;
  staff: { id: string; name: string; color: string }[];
  onUpdated: (message: string) => void;
  onError: (message: string) => void;
}) {
  const [note, setNote] = useState("");
  const [ownerId, setOwnerId] = useState(lead.ownerId ?? "");
  const [value, setValue] = useState(String(lead.value));
  const [nextAction, setNextAction] = useState(lead.nextActionAt ? lead.nextActionAt.slice(0, 10) : "");
  const [busy, setBusy] = useState<string | null>(null);
  const [activities, setActivities] = useState<{ body: string; actor: string; when: string }[]>([]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={LEAD_STAGE_META[lead.stage as LeadStage]?.tone ?? "neutral"}>{LEAD_STAGE_META[lead.stage as LeadStage]?.label ?? lead.stage}</Badge>
        <span className="text-[11.5px] text-[var(--muted)]">활동 {lead.activityCount}건</span>
        {lead.customerId ? (
          <Link href={`/app/customers/${lead.customerId}`} className="ml-auto text-[11.5px] font-medium text-[var(--brand)] hover:underline">
            고객 프로필 →
          </Link>
        ) : null}
      </div>

      <dl className="space-y-2 rounded-xl border border-[var(--line)] bg-[var(--surface-2)] p-3 text-[12px]">
        <div className="flex justify-between">
          <dt className="text-[var(--muted)]">누적 방문</dt>
          <dd className="text-[var(--ink)]">{lead.visitCount}회</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-[var(--muted)]">누적 결제</dt>
          <dd className="text-[var(--ink)]">{formatCurrency(lead.totalSpent)}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-[var(--muted)]">최근 변경</dt>
          <dd className="text-[var(--ink-soft)]">{relativeTimeKo(new Date(lead.updatedAt))}</dd>
        </div>
        {lead.interestName ? (
          <div className="flex justify-between">
            <dt className="text-[var(--muted)]">관심 서비스</dt>
            <dd className="text-[var(--ink)]">{lead.interestName}</dd>
          </div>
        ) : null}
      </dl>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <Label>담당자</Label>
          <Select value={ownerId} onChange={(event) => setOwnerId(event.target.value)} className="text-[12.5px]">
            <option value="">미배정</option>
            {staff.map((member) => (
              <option key={member.id} value={member.id}>
                {member.name}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label>예상 금액</Label>
          <Input value={value} onChange={(event) => setValue(event.target.value.replace(/[^\d]/g, ""))} className="text-[12.5px]" inputMode="numeric" />
        </div>
      </div>
      <div>
        <Label>다음 연락 예정일</Label>
        <Input type="date" value={nextAction} onChange={(event) => setNextAction(event.target.value)} className="text-[12.5px]" />
      </div>
      <Button
        size="sm"
        variant="secondary"
        disabled={busy === "update"}
        onClick={async () => {
          setBusy("update");
          const result = await updateLeadAction({
            leadId: lead.id,
            ownerId: ownerId || null,
            value: Number(value) || 0,
            nextActionAt: nextAction ? `${nextAction}T10:00:00+09:00` : null,
          });
          setBusy(null);
          if (result.ok) onUpdated(result.message ?? "저장했습니다.");
          else onError(result.error ?? "저장하지 못했습니다.");
        }}
      >
        {busy === "update" ? <LoaderCircle size={13} className="animate-spin" /> : null} 정보 저장
      </Button>

      <div className="h-px bg-[var(--line)]" />

      <div>
        <Label htmlFor="lead-note">상담 메모 추가</Label>
        <Textarea id="lead-note" value={note} onChange={(event) => setNote(event.target.value)} placeholder="예: 12/20 재방문 의사, 예약금 안내 완료" className="min-h-[70px] text-[12.5px]" />
        <Button
          size="sm"
          className="mt-2"
          disabled={busy === "note" || note.trim().length < 1}
          onClick={async () => {
            setBusy("note");
            const result = await addLeadNoteAction(lead.id, note);
            setBusy(null);
            if (result.ok) {
              setActivities((current) => [{ body: note, actor: "나", when: "방금 전" }, ...current]);
              setNote("");
              onUpdated(result.message ?? "저장했습니다.");
            } else {
              onError(result.error ?? "저장하지 못했습니다.");
            }
          }}
        >
          {busy === "note" ? <LoaderCircle size={13} className="animate-spin" /> : null} 메모 추가
        </Button>
      </div>

      {activities.length > 0 ? (
        <ul className="space-y-1.5">
          {activities.map((activity, index) => (
            <li key={index} className="rounded-lg bg-[var(--surface-2)] px-2.5 py-2 text-[11.5px] text-[var(--ink-soft)]">
              {activity.body}
              <span className="ml-1 text-[10px] text-[var(--muted)]">· {activity.when}</span>
            </li>
          ))}
        </ul>
      ) : null}

      {lead.note ? (
        <div>
          <p className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--muted)]">요약 메모</p>
          <p className="mt-1 whitespace-pre-wrap text-[12px] text-[var(--ink-soft)]">{lead.note}</p>
        </div>
      ) : null}
    </div>
  );
}

function NewLeadModal({
  open,
  onClose,
  staff,
  services,
  onDone,
  onError,
}: {
  open: boolean;
  onClose: () => void;
  staff: { id: string; name: string; color: string }[];
  services: { id: string; name: string; price: number }[];
  onDone: (message: string) => void;
  onError: (message: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="리드 추가"
      description="전화·SNS·방문 문의를 파이프라인에 등록합니다."
      footer={
        <div className="flex items-center justify-end gap-2">
          <Button size="sm" variant="ghost" onClick={onClose}>
            취소
          </Button>
          <Button size="sm" form="new-lead-form" type="submit" disabled={pending}>
            {pending ? <LoaderCircle size={13} className="animate-spin" /> : <UserPlus size={13} />} 등록
          </Button>
        </div>
      }
    >
      <form
        id="new-lead-form"
        action={async (formData) => {
          setPending(true);
          setError(null);
          const result = await createLeadAction(formData);
          setPending(false);
          if (result.ok) onDone(result.message ?? "리드를 추가했습니다.");
          else {
            setError(result.error ?? "등록하지 못했습니다.");
            onError(result.error ?? "등록하지 못했습니다.");
          }
        }}
        className="space-y-3"
      >
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="lead-name">이름</Label>
            <Input id="lead-name" name="name" placeholder="김서연" required />
          </div>
          <div>
            <Label htmlFor="lead-phone">연락처</Label>
            <Input id="lead-phone" name="phone" placeholder="010-1234-5678" required />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="lead-stage">단계</Label>
            <Select id="lead-stage" name="stage" defaultValue="NEW">
              {STAGE_ORDER.map((stage) => (
                <option key={stage} value={stage}>
                  {LEAD_STAGE_META[stage].label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="lead-source">유입 경로</Label>
            <Select id="lead-source" name="source" defaultValue="PORTAL">
              {Object.entries(CHANNEL_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="lead-interest">관심 서비스</Label>
            <Select id="lead-interest" name="interestId" defaultValue="">
              <option value="">선택 안 함</option>
              {services.map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="lead-owner">담당자</Label>
            <Select id="lead-owner" name="ownerId" defaultValue="">
              <option value="">미배정</option>
              {staff.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.name}
                </option>
              ))}
            </Select>
          </div>
        </div>
        <div>
          <Label htmlFor="lead-value">예상 금액</Label>
          <Input id="lead-value" name="value" placeholder="120000" inputMode="numeric" />
        </div>
        <div>
          <Label htmlFor="lead-note">메모</Label>
          <Textarea id="lead-note" name="note" placeholder="문의 내용, 희망 시간대 등" className="min-h-[70px]" />
        </div>
        {error ? <p className="text-[12px] text-rose-600">{error}</p> : null}
      </form>
    </Modal>
  );
}
