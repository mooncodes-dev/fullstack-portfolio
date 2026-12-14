"use client";

import { CalendarClock, LoaderCircle, Mail, Pencil, Phone, Plus, ShieldCheck, Trash2, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { inviteMemberAction, removeMemberAction, saveStaffAction, toggleStaffAction } from "@/app/actions/settings";
import { Modal } from "@/components/ui/modal";
import { Avatar, Badge, Button, Card, CardHeader, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { ROLE_LABELS } from "@/lib/constants";
import { formatCurrency, formatPhone } from "@/lib/format";
import { weekdayKo } from "@/lib/time";

type StaffMember = {
  id: string;
  name: string;
  title: string | null;
  phone: string | null;
  email: string | null;
  color: string;
  bio: string | null;
  isActive: boolean;
  serviceIds: string[];
  hours: { weekday: number; startTime: string; endTime: string; isOff: boolean }[];
  upcomingCount: number;
  monthRevenue: number;
};

type Member = { id: string; name: string; email: string; role: string; isSelf: boolean };

export function TeamManager({
  staff,
  services,
  members,
  canManage,
}: {
  staff: StaffMember[];
  services: { id: string; name: string }[];
  members: Member[];
  canManage: boolean;
}) {
  const router = useRouter();
  const [editing, setEditing] = useState<StaffMember | "new" | null>(null);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [toast, setToast] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  return (
    <div className="space-y-4">
      {toast ? (
        <div
          className={cn(
            "rounded-lg border px-3 py-2 text-[12px]",
            toast.tone === "ok" ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300" : "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300",
          )}
        >
          {toast.text}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[15px] font-bold tracking-[-0.02em] text-[var(--ink)]">담당자</h2>
          <p className="text-[12px] text-[var(--muted)]">담당자별 시술 매핑과 근무 시간이 예약 가능한 시간을 결정합니다.</p>
        </div>
        <div className="flex gap-2">
          {canManage ? (
            <Button size="sm" variant="secondary" onClick={() => setInviteOpen(true)}>
              <UserPlus size={14} /> 계정 초대
            </Button>
          ) : null}
          <Button size="sm" onClick={() => setEditing("new")}>
            <Plus size={14} /> 담당자 추가
          </Button>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {staff.map((member) => (
          <Card key={member.id} className="p-4">
            <div className="flex items-start gap-3">
              <Avatar name={member.name} size={40} color={member.color} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <p className="truncate text-[13.5px] font-semibold text-[var(--ink)]">{member.name}</p>
                  {member.title ? <span className="text-[10.5px] text-[var(--muted)]">{member.title}</span> : null}
                  {!member.isActive ? <Badge tone="neutral">비활성</Badge> : null}
                </div>
                <div className="mt-0.5 flex flex-col gap-0.5 text-[10.5px] text-[var(--muted)]">
                  {member.phone ? (
                    <span className="inline-flex items-center gap-1">
                      <Phone size={9} /> {formatPhone(member.phone)}
                    </span>
                  ) : null}
                  {member.email ? (
                    <span className="inline-flex items-center gap-1 truncate">
                      <Mail size={9} /> {member.email}
                    </span>
                  ) : null}
                </div>
              </div>
              <button type="button" onClick={() => setEditing(member)} className="rounded p-1 text-[var(--muted)] hover:text-[var(--ink)]" aria-label="수정">
                <Pencil size={13} />
              </button>
            </div>

            <div className="mt-3 flex flex-wrap gap-1">
              {member.serviceIds.length > 0 ? (
                member.serviceIds.slice(0, 4).map((id) => {
                  const service = services.find((item) => item.id === id);
                  return service ? (
                    <span key={id} className="rounded bg-[var(--surface-2)] px-1.5 py-0.5 text-[9.5px] text-[var(--ink-soft)]">
                      {service.name}
                    </span>
                  ) : null;
                })
              ) : (
                <span className="text-[10px] text-[var(--muted)]">매핑된 서비스 없음</span>
              )}
              {member.serviceIds.length > 4 ? <span className="text-[9.5px] text-[var(--muted)]">+{member.serviceIds.length - 4}</span> : null}
            </div>

            <div className="mt-3 space-y-1 rounded-lg bg-[var(--surface-2)] p-2">
              {member.hours
                .filter((hour) => !hour.isOff && hour.weekday >= 1 && hour.weekday <= 6)
                .slice(0, 6)
                .map((hour) => (
                  <div key={hour.weekday} className="flex items-center justify-between text-[10px] text-[var(--muted)]">
                    <span>{weekdayKo(hour.weekday)}</span>
                    <span className="tabular-nums">
                      {hour.startTime}–{hour.endTime}
                    </span>
                  </div>
                ))}
              {member.hours.filter((hour) => !hour.isOff).length === 0 ? <p className="text-[10px] text-[var(--muted)]">등록된 근무 시간이 없습니다.</p> : null}
            </div>

            <div className="mt-3 flex items-center justify-between border-t border-[var(--line)] pt-3">
              <div>
                <p className="text-[10px] text-[var(--muted)]">이번 달 예약</p>
                <p className="text-[13px] font-semibold tabular-nums text-[var(--ink)]">{member.upcomingCount}건</p>
              </div>
              <div className="text-right">
                <p className="text-[10px] text-[var(--muted)]">이번 달 매출</p>
                <p className="text-[13px] font-semibold tabular-nums text-[var(--ink)]">{formatCurrency(member.monthRevenue)}</p>
              </div>
              <button
                type="button"
                onClick={async () => {
                  setBusy(member.id);
                  const result = await toggleStaffAction(member.id, !member.isActive);
                  setBusy(null);
                  setToast({ tone: result.ok ? "ok" : "error", text: result.message ?? result.error ?? "" });
                  router.refresh();
                }}
                className="shrink-0 rounded-md px-1.5 py-1 text-[10.5px] font-medium text-[var(--brand)] hover:bg-[var(--brand-soft)]"
              >
                {busy === member.id ? "처리 중…" : member.isActive ? "비활성화" : "활성화"}
              </button>
            </div>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader title="매장 계정 · 권한" description="매니저는 운영 전반, 담당자는 예약·고객 응대만 가능합니다." icon={<ShieldCheck size={15} />} />
        <ul className="divide-y divide-[var(--line)]">
          {members.map((member) => (
            <li key={member.id} className="flex items-center gap-3 px-4 py-2.5">
              <Avatar name={member.name} size={28} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-[12.5px] font-medium text-[var(--ink)]">
                  {member.name} {member.isSelf ? <span className="text-[10px] text-[var(--muted)]">(나)</span> : null}
                </p>
                <p className="truncate text-[10.5px] text-[var(--muted)]">{member.email}</p>
              </div>
              <Badge tone={member.role === "OWNER" ? "brand" : member.role === "MANAGER" ? "info" : "neutral"}>{ROLE_LABELS[member.role] ?? member.role}</Badge>
              {canManage && !member.isSelf && member.role !== "OWNER" ? (
                <button
                  type="button"
                  onClick={async () => {
                    const result = await removeMemberAction(member.id);
                    setToast({ tone: result.ok ? "ok" : "error", text: result.message ?? result.error ?? "" });
                    router.refresh();
                  }}
                  className="rounded p-1 text-[var(--muted)] hover:text-rose-600"
                  aria-label="멤버 제거"
                >
                  <Trash2 size={13} />
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      </Card>

      <StaffModal editing={editing} services={services} onClose={() => setEditing(null)} onSaved={(message) => { setEditing(null); setToast({ tone: "ok", text: message }); router.refresh(); }} />
      <InviteModal open={inviteOpen} onClose={() => setInviteOpen(false)} onDone={(message, ok) => { setInviteOpen(false); setToast({ tone: ok ? "ok" : "error", text: message }); router.refresh(); }} />
    </div>
  );
}

function StaffModal({
  editing,
  services,
  onClose,
  onSaved,
}: {
  editing: StaffMember | "new" | null;
  services: { id: string; name: string }[];
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isEdit = editing !== null && editing !== "new";
  const COLORS = ["#4F46E5", "#0EA5E9", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#EC4899", "#14B8A6"];

  return (
    <Modal open={editing !== null} onClose={onClose} title={isEdit ? "담당자 수정" : "담당자 추가"} description="근무 시간과 담당 서비스를 설정합니다." width="max-w-2xl">
      {editing !== null ? (
        <form
          action={async (formData) => {
            setPending(true);
            setError(null);
            const result = await saveStaffAction(formData);
            setPending(false);
            if (result.ok) onSaved(result.message ?? "저장했습니다.");
            else setError(result.error ?? "저장하지 못했습니다.");
          }}
          className="space-y-3"
        >
          {isEdit ? <input type="hidden" name="id" value={editing.id} /> : null}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <Label htmlFor="staff-name">이름</Label>
              <Input id="staff-name" name="name" defaultValue={isEdit ? editing.name : ""} placeholder="김하늘" required />
            </div>
            <div>
              <Label htmlFor="staff-title">직책</Label>
              <Input id="staff-title" name="title" defaultValue={isEdit ? editing.title ?? "" : ""} placeholder="원장 / 디자이너 / 실장" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <Label htmlFor="staff-phone">연락처</Label>
              <Input id="staff-phone" name="phone" defaultValue={isEdit ? editing.phone ?? "" : ""} placeholder="010-0000-0000" />
            </div>
            <div>
              <Label htmlFor="staff-email">이메일</Label>
              <Input id="staff-email" name="email" type="email" defaultValue={isEdit ? editing.email ?? "" : ""} placeholder="staff@store.com" />
            </div>
          </div>
          <div>
            <Label htmlFor="staff-bio">소개</Label>
            <Textarea id="staff-bio" name="bio" defaultValue={isEdit ? editing.bio ?? "" : ""} className="min-h-[56px] text-[12px]" placeholder="고객에게 노출되는 한 줄 소개" />
          </div>
          <div>
            <Label>컬러</Label>
            <div className="flex flex-wrap gap-1.5">
              {COLORS.map((color) => (
                <label key={color} className="cursor-pointer">
                  <input type="radio" name="color" value={color} defaultChecked={isEdit ? editing.color === color : color === COLORS[0]} className="peer sr-only" />
                  <span className="block h-6 w-6 rounded-full ring-offset-2 peer-checked:ring-2 peer-checked:ring-[var(--ink)]" style={{ background: color }} />
                </label>
              ))}
            </div>
          </div>

          <div>
            <Label>담당 서비스</Label>
            <div className="grid max-h-[120px] grid-cols-2 gap-1 overflow-y-auto rounded-lg border border-[var(--line)] p-2">
              {services.map((service) => (
                <label key={service.id} className="flex items-center gap-1.5 text-[11.5px] text-[var(--ink-soft)]">
                  <input
                    type="checkbox"
                    name="serviceIds"
                    value={service.id}
                    defaultChecked={isEdit ? editing.serviceIds.includes(service.id) : true}
                    className="h-3.5 w-3.5 rounded"
                  />
                  {service.name}
                </label>
              ))}
            </div>
          </div>

          <div>
            <Label>근무 시간</Label>
            <div className="space-y-1.5">
              {[1, 2, 3, 4, 5, 6, 0].map((weekday) => {
                const hour = isEdit ? editing.hours.find((item) => item.weekday === weekday) : undefined;
                return (
                  <div key={weekday} className="flex items-center gap-2">
                    <span className="w-5 text-[11px] text-[var(--muted)]">{weekdayKo(weekday)}</span>
                    <Input type="time" name={`start-${weekday}`} defaultValue={hour?.startTime ?? "10:00"} required className="h-7 w-[104px] text-[11.5px]" />
                    <span className="text-[var(--muted)]">–</span>
                    <Input type="time" name={`end-${weekday}`} defaultValue={hour?.endTime ?? (weekday === 6 ? "17:00" : "19:00")} required className="h-7 w-[104px] text-[11.5px]" />
                    <label className="flex items-center gap-1 text-[10.5px] text-[var(--muted)]">
                      <input type="checkbox" name={`off-${weekday}`} defaultChecked={weekday === 0 || hour?.isOff} className="h-3 w-3 rounded" /> 휴무
                    </label>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="flex items-center gap-4 text-[11.5px] text-[var(--muted)]">
            <label className="flex items-center gap-1.5">
              <input type="checkbox" name="isActive" defaultChecked={isEdit ? editing.isActive : true} className="h-3.5 w-3.5 rounded" /> 활성 (예약 받기)
            </label>
          </div>

          {error ? <p className="text-[12px] text-rose-600">{error}</p> : null}

          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={onClose}>
              취소
            </Button>
            <Button type="submit" size="sm" disabled={pending}>
              {pending ? <LoaderCircle size={13} className="animate-spin" /> : null} 저장
            </Button>
          </div>
        </form>
      ) : null}
    </Modal>
  );
}

function InviteModal({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: (message: string, ok: boolean) => void }) {
  const [pending, setPending] = useState(false);
  return (
    <Modal open={open} onClose={onClose} title="계정 초대" description="매장 콘솔에 접근할 직원 계정을 추가합니다.">
      <form
        action={async (formData) => {
          setPending(true);
          const result = await inviteMemberAction(formData);
          setPending(false);
          onDone(result.message ?? result.error ?? "", result.ok);
        }}
        className="space-y-3"
      >
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="invite-name">이름</Label>
            <Input id="invite-name" name="name" placeholder="김하늘" />
          </div>
          <div>
            <Label htmlFor="invite-role">권한</Label>
            <Select id="invite-role" name="role" defaultValue="STAFF">
              <option value="STAFF">담당자 (예약·고객)</option>
              <option value="MANAGER">매니저 (운영 전반)</option>
            </Select>
          </div>
        </div>
        <div>
          <Label htmlFor="invite-email">이메일</Label>
          <Input id="invite-email" name="email" type="email" placeholder="staff@store.com" required />
        </div>
        <p className="text-[11px] text-[var(--muted)]">
          새 계정은 임시 비밀번호가 발급됩니다. 기존 계정은 같은 이메일로 로그인해 매장을 추가할 수 있습니다.
        </p>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            취소
          </Button>
          <Button type="submit" size="sm" disabled={pending}>
            {pending ? <LoaderCircle size={13} className="animate-spin" /> : <UserPlus size={13} />} 초대
          </Button>
        </div>
      </form>
    </Modal>
  );
}
