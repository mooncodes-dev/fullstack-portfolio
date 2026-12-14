"use client";

import { BookOpen, LoaderCircle, Pencil, Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { deleteFaqAction, deleteQuestionAction, saveFaqAction, saveQuestionAction } from "@/app/actions/settings";
import { Modal } from "@/components/ui/modal";
import { Badge, Button, Card, CardHeader, EmptyState, Input, Label, Select, Textarea, cn } from "@/components/ui";
import { FAQ_CATEGORIES } from "@/lib/constants";

type Faq = { id: string; question: string; answer: string; category: string; keywords: string; isActive: boolean };
type Question = { id: string; label: string; type: string; required: boolean };

const CATEGORY_LABEL: Record<string, string> = Object.fromEntries(FAQ_CATEGORIES.map((category) => [category.value, category.label]));

export function FaqManager({ faqs, questions }: { faqs: Faq[]; questions: Question[] }) {
  const router = useRouter();
  const [editing, setEditing] = useState<Faq | "new" | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  return (
    <div className="grid gap-4 xl:grid-cols-[1.5fr_1fr]">
      <Card>
        <CardHeader
          title="지식베이스 (FAQ)"
          description="AI 상담 봇이 이 답변을 근거로 응대합니다. 키워드는 쉼표로 구분하세요."
          action={
            <Button size="sm" onClick={() => setEditing("new")}>
              <Plus size={13} /> FAQ 추가
            </Button>
          }
        />
        <ul className="divide-y divide-[var(--line)]">
          {faqs.map((faq) => (
            <li key={faq.id} className="px-5 py-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <p className="text-[12.5px] font-semibold text-[var(--ink)]">{faq.question}</p>
                    <Badge tone="neutral">{CATEGORY_LABEL[faq.category] ?? faq.category}</Badge>
                    {!faq.isActive ? <Badge tone="neutral">비활성</Badge> : null}
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-[11.5px] leading-relaxed text-[var(--muted)]">{faq.answer}</p>
                  {faq.keywords ? (
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {faq.keywords.split(",").filter(Boolean).map((keyword) => (
                        <span key={keyword} className="rounded bg-[var(--surface-2)] px-1.5 py-0.5 text-[9.5px] text-[var(--muted)]">
                          #{keyword.trim()}
                        </span>
                      ))}
                    </div>
                  ) : null}
                </div>
                <div className="flex shrink-0 gap-1">
                  <button type="button" onClick={() => setEditing(faq)} className="rounded-md p-1 text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--ink)]" aria-label="수정">
                    <Pencil size={13} />
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      setBusy(faq.id);
                      await deleteFaqAction(faq.id);
                      setBusy(null);
                      router.refresh();
                    }}
                    className="rounded-md p-1 text-[var(--muted)] hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10"
                    aria-label="삭제"
                  >
                    {busy === faq.id ? <LoaderCircle size={13} className="animate-spin" /> : <Trash2 size={13} />}
                  </button>
                </div>
              </div>
            </li>
          ))}
          {faqs.length === 0 ? <EmptyState icon={<BookOpen size={18} />} title="등록된 FAQ가 없습니다" description="자주 받는 질문을 등록하면 AI가 바로 응대합니다." /> : null}
        </ul>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader title="예약 설문 문항" description="예약 4단계에서 고객에게 묻는 질문" />
          <ul className="divide-y divide-[var(--line)]">
            {questions.map((question) => (
              <li key={question.id} className="flex items-center justify-between gap-2 px-4 py-2.5">
                <div className="min-w-0">
                  <p className="truncate text-[12px] text-[var(--ink)]">{question.label}</p>
                  <p className="text-[10px] text-[var(--muted)]">
                    {question.type === "TEXT" ? "주관식" : question.type === "SELECT" ? "선택형" : "체크박스"} · {question.required ? "필수" : "선택"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await deleteQuestionAction(question.id);
                    router.refresh();
                  }}
                  className="rounded p-1 text-[var(--muted)] hover:text-rose-600"
                  aria-label="삭제"
                >
                  <Trash2 size={13} />
                </button>
              </li>
            ))}
            {questions.length === 0 ? <li className="px-4 py-5 text-center text-[11.5px] text-[var(--muted)]">문항이 없습니다.</li> : null}
          </ul>
          <form action={async (formData) => { await saveQuestionAction(formData); router.refresh(); }} className="space-y-2 border-t border-[var(--line)] p-4">
            <Label htmlFor="question-label">문항 추가</Label>
            <Input id="question-label" name="label" placeholder="알레르기나 주의할 점이 있나요?" />
            <div className="flex gap-2">
              <Select name="type" className="text-[12px]">
                <option value="TEXT">주관식</option>
                <option value="SELECT">선택형</option>
              </Select>
              <Button size="sm" type="submit" variant="secondary">
                추가
              </Button>
            </div>
            <label className="flex items-center gap-1.5 text-[11px] text-[var(--muted)]">
              <input type="checkbox" name="required" className="h-3.5 w-3.5 rounded border-[var(--line-strong)]" /> 필수 응답
            </label>
          </form>
        </Card>

        <Card className="p-4">
          <p className="text-[11.5px] font-semibold text-[var(--ink)]">지식베이스 활용 팁</p>
          <ul className="mt-1.5 space-y-1 text-[11.5px] leading-relaxed text-[var(--muted)]">
            <li>· 질문에는 고객이 실제로 쓰는 단어를 포함하세요. (예: &lsquo;주차&rsquo;, &lsquo;발렛&rsquo;)</li>
            <li>· 키워드는 동의어를 여러 개 넣을수록 매칭률이 올라갑니다.</li>
            <li>· 가격은 서비스 메뉴에서 자동 반영되므로 FAQ에는 예외 조건만 적으세요.</li>
          </ul>
        </Card>
      </div>

      <FaqModal editing={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); router.refresh(); }} />
    </div>
  );
}

function FaqModal({ editing, onClose, onSaved }: { editing: Faq | "new" | null; onClose: () => void; onSaved: () => void }) {
  const [pending, setPending] = useState(false);
  const isEdit = editing !== null && editing !== "new";

  return (
    <Modal open={editing !== null} onClose={onClose} title={isEdit ? "FAQ 수정" : "FAQ 추가"} description="AI 상담 봇의 응대 근거가 됩니다.">
      {editing !== null ? (
        <form
          action={async (formData) => {
            setPending(true);
            const result = await saveFaqAction(formData);
            setPending(false);
            if (result.ok) onSaved();
          }}
          className="space-y-3"
        >
          {isEdit ? <input type="hidden" name="id" value={editing.id} /> : null}
          <div>
            <Label htmlFor="faq-question">질문</Label>
            <Input id="faq-question" name="question" defaultValue={isEdit ? editing.question : ""} placeholder="주차는 어떻게 하나요?" required />
          </div>
          <div>
            <Label htmlFor="faq-answer">답변</Label>
            <Textarea id="faq-answer" name="answer" defaultValue={isEdit ? editing.answer : ""} placeholder="건물 지하 주차장 2시간 무료입니다." className="min-h-[110px]" required />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <Label htmlFor="faq-category">카테고리</Label>
              <Select id="faq-category" name="category" defaultValue={isEdit ? editing.category : "GENERAL"}>
                {FAQ_CATEGORIES.map((category) => (
                  <option key={category.value} value={category.value}>
                    {category.label}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="faq-keywords" hint="쉼표 구분">
                키워드
              </Label>
              <Input id="faq-keywords" name="keywords" defaultValue={isEdit ? editing.keywords : ""} placeholder="주차,주차장,발렛" />
            </div>
          </div>
          <label className={cn("flex items-center gap-1.5 text-[11.5px] text-[var(--muted)]")}>
            <input type="checkbox" name="isActive" defaultChecked={isEdit ? editing.isActive : true} className="h-3.5 w-3.5 rounded border-[var(--line-strong)]" /> 활성화
          </label>
          <div className="flex justify-end gap-2 pt-1">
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
