"use client";

import { Clock, LoaderCircle, Pencil, Plus, Scissors, Trash2, Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { createCategoryAction, deleteServiceAction, saveServiceAction } from "@/app/actions/settings";
import { Modal } from "@/components/ui/modal";
import { Badge, Button, Card, EmptyState, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { formatCurrency, formatDuration } from "@/lib/format";

type Service = {
  id: string;
  name: string;
  description: string | null;
  durationMin: number;
  bufferMin: number;
  price: number;
  depositRequired: boolean;
  isActive: boolean;
  categoryId: string | null;
  categoryName: string;
  preparation: string | null;
  aftercare: string | null;
  staffCount: number;
  bookingCount: number;
};

type Category = { id: string; name: string };

export function ServiceManager({
  services,
  categories,
  currency,
}: {
  services: Service[];
  categories: Category[];
  currency: string;
}) {
  const router = useRouter();
  const [editing, setEditing] = useState<Service | "new" | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  return (
    <div className="space-y-4">
      {toast ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-[12px] text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300">{toast}</div> : null}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[16px] font-bold tracking-[-0.02em] text-[var(--ink)]">서비스 메뉴</h2>
          <p className="text-[12px] text-[var(--muted)]">예약 페이지에 노출되는 시술·진료·수업 목록입니다. 소요 시간으로 잔여 시간이 계산됩니다.</p>
        </div>
        <Button size="sm" onClick={() => setEditing("new")}>
          <Plus size={14} /> 서비스 추가
        </Button>
      </div>

      {[...categories, { id: "", name: "미분류" }].map((category) => {
        const list = services.filter((service) => (category.id === "" ? !service.categoryId : service.categoryId === category.id));
        if (list.length === 0) return null;
        return (
          <Card key={category.id} className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-[var(--line)] bg-[var(--surface-2)] px-4 py-2">
              <p className="text-[12px] font-semibold text-[var(--ink)]">{category.name}</p>
              <span className="text-[10.5px] text-[var(--muted)]">{list.length}개</span>
            </div>
            <ul className="divide-y divide-[var(--line)]">
              {list.map((service) => (
                <li key={service.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <p className={cn("text-[13px] font-semibold", service.isActive ? "text-[var(--ink)]" : "text-[var(--muted)] line-through")}>{service.name}</p>
                      {service.depositRequired ? <Badge tone="brand">예약금</Badge> : null}
                      {!service.isActive ? <Badge tone="neutral">판매 중지</Badge> : null}
                    </div>
                    <p className="mt-0.5 line-clamp-1 text-[11.5px] text-[var(--muted)]">{service.description ?? "설명 없음"}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-3 text-[10.5px] text-[var(--muted)]">
                      <span className="inline-flex items-center gap-1">
                        <Clock size={10} /> {formatDuration(service.durationMin)}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Users size={10} /> 담당 {service.staffCount}명
                      </span>
                      <span>예약 {service.bookingCount}건</span>
                    </div>
                  </div>
                  <p className="text-[13px] font-semibold tabular-nums text-[var(--ink)]">{formatCurrency(service.price)}</p>
                  <div className="flex gap-1">
                    <button type="button" onClick={() => setEditing(service)} className="rounded-md p-1.5 text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]" aria-label="수정">
                      <Pencil size={13} />
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        setBusy(service.id);
                        const result = await deleteServiceAction(service.id);
                        setBusy(null);
                        setToast(result.message ?? "");
                        router.refresh();
                      }}
                      className="rounded-md p-1.5 text-[var(--muted)] hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10"
                      aria-label="삭제"
                    >
                      {busy === service.id ? <LoaderCircle size={13} className="animate-spin" /> : <Trash2 size={13} />}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        );
      })}

      {services.length === 0 ? <EmptyState icon={<Scissors size={18} />} title="서비스가 없습니다" description="첫 서비스를 추가하면 예약 페이지에 바로 노출됩니다." /> : null}

      <Card className="p-4">
        <p className="text-[11.5px] font-semibold text-[var(--ink)]">카테고리 추가</p>
        <form
          action={async (formData) => {
            const result = await createCategoryAction(formData);
            setToast(result.message ?? result.error ?? "");
            router.refresh();
          }}
          className="mt-2 flex gap-2"
        >
          <Input name="name" placeholder="예: 헤어, 네일, 진료" className="h-8 max-w-[240px] text-[12px]" />
          <Button size="sm" type="submit" variant="secondary">
            추가
          </Button>
        </form>
      </Card>

      <ServiceModal
        editing={editing}
        categories={categories}
        currency={currency}
        onClose={() => setEditing(null)}
        onSaved={(message) => {
          setEditing(null);
          setToast(message);
          router.refresh();
        }}
      />
    </div>
  );
}

function ServiceModal({
  editing,
  categories,
  onClose,
  onSaved,
}: {
  editing: Service | "new" | null;
  categories: Category[];
  currency: string;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isEdit = editing !== null && editing !== "new";

  return (
    <Modal open={editing !== null} onClose={onClose} title={isEdit ? "서비스 수정" : "서비스 추가"} description="소요 시간과 버퍼로 예약 가능한 시간이 자동 계산됩니다.">
      {editing !== null ? (
        <form
          action={async (formData) => {
            setPending(true);
            setError(null);
            const result = await saveServiceAction(formData);
            setPending(false);
            if (result.ok) onSaved(result.message ?? "저장했습니다.");
            else setError(result.error ?? "저장하지 못했습니다.");
          }}
          className="space-y-3"
        >
          {isEdit ? <input type="hidden" name="id" value={editing.id} /> : null}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <Label htmlFor="service-name">이름</Label>
              <Input id="service-name" name="name" defaultValue={isEdit ? editing.name : ""} placeholder="프리미엄 컷" required />
            </div>
            <div>
              <Label htmlFor="service-category">카테고리</Label>
              <Select id="service-category" name="categoryId" defaultValue={isEdit ? editing.categoryId ?? "" : categories[0]?.id ?? ""}>
                <option value="">미분류</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div>
            <Label htmlFor="service-description">설명</Label>
            <Textarea id="service-description" name="description" defaultValue={isEdit ? editing.description ?? "" : ""} className="min-h-[64px] text-[12.5px]" placeholder="고객에게 보여질 설명" />
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div>
              <Label htmlFor="service-price">가격(원)</Label>
              <Input id="service-price" name="price" defaultValue={isEdit ? editing.price : 0} inputMode="numeric" />
            </div>
            <div>
              <Label htmlFor="service-duration">소요(분)</Label>
              <Input id="service-duration" name="durationMin" type="number" min={10} step={5} defaultValue={isEdit ? editing.durationMin : 60} />
            </div>
            <div>
              <Label htmlFor="service-buffer">정리(분)</Label>
              <Input id="service-buffer" name="bufferMin" type="number" min={0} step={5} defaultValue={isEdit ? editing.bufferMin : 10} />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <Label htmlFor="service-preparation">방문 전 안내</Label>
              <Textarea id="service-preparation" name="preparation" defaultValue={isEdit ? editing.preparation ?? "" : ""} className="min-h-[56px] text-[11.5px]" placeholder="예: 시술 전날 샴푸 금지" />
            </div>
            <div>
              <Label htmlFor="service-aftercare">시술 후 안내</Label>
              <Textarea id="service-aftercare" name="aftercare" defaultValue={isEdit ? editing.aftercare ?? "" : ""} className="min-h-[56px] text-[11.5px]" placeholder="예: 48시간 사우나 금지" />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-[11.5px] text-[var(--muted)]">
            <label className="flex items-center gap-1.5">
              <input type="checkbox" name="depositRequired" defaultChecked={isEdit ? editing.depositRequired : false} className="h-3.5 w-3.5 rounded" /> 예약금 필요
            </label>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" name="isActive" defaultChecked={isEdit ? editing.isActive : true} className="h-3.5 w-3.5 rounded" /> 판매 중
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
