"use client";

import { MessageCircleQuestion, Send } from "lucide-react";
import { useState } from "react";
import { api, problemText, type Question, type Submission } from "@/lib/api";
import { Pill } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { Alert, Empty } from "./ui/Feedback";
import { Field, Textarea } from "./ui/Field";

type Props = { submission: Submission; questions: Question[]; onSent: () => void; onSegment: (id: string) => void };

export function QuestionsView({ submission, questions, onSent, onSegment }: Props) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const open = questions.filter((q) => q.state === "open");
  const canAnswer = ["needs_ba", "escalated"].includes(submission.status);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const filled = Object.fromEntries(Object.entries(answers).filter(([, v]) => v.trim() !== ""));
    const { error: err } = await api.POST("/api/submissions/{submission_id}/answers", {
      params: { path: { submission_id: submission.id } },
      body: { answers: filled },
    });
    if (err) return setError(problemText(err));
    setAnswers({});
    onSent();
  }

  if (questions.length === 0) {
    return <Empty icon={MessageCircleQuestion} title="Không có câu hỏi mở nào" />;
  }
  return (
    <form onSubmit={send} className="space-y-4">
      <Alert message={error} />
      {questions.map((q) => (
        <Card key={q.id}>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <strong className="font-mono text-sm">{q.kb_id}</strong>
            {q.blocking ? <Pill tone="bad">Chặn</Pill> : <Pill tone="info">Không chặn</Pill>}
            {q.state === "answered" ? <Pill tone="ok">Đã trả lời</Pill> : null}
          </div>
          <p>{q.text}</p>
          {q.asked_to ? <p className="mt-1 text-sm text-muted">Người trả lời được: {q.asked_to}</p> : null}
          {q.segment_id ? (
            <Button className="mt-3" size="sm" variant="secondary" onClick={() => onSegment(q.segment_id ?? "")}>
              Xem đoạn gốc {q.segment_id}
            </Button>
          ) : null}
          {q.state === "answered" ? (
            <p className="mt-3 rounded-lg bg-surface-2 p-3 text-sm"><strong>Trả lời:</strong> {q.answer_text}</p>
          ) : (
            <Field id={`tra-loi-${q.id}`} label="Câu trả lời của BA" className="mt-3">
              <Textarea
                id={`tra-loi-${q.id}`}
                rows={3}
                disabled={!canAnswer}
                value={answers[q.kb_id] ?? ""}
                onChange={(e) => setAnswers({ ...answers, [q.kb_id]: e.target.value })}
              />
            </Field>
          )}
        </Card>
      ))}
      {open.length > 0 ? (
        <Button type="submit" disabled={!canAnswer || Object.values(answers).every((v) => v.trim() === "")}>
          <Send aria-hidden className="size-4" />
          Gửi trả lời và chạy lại vòng sửa
        </Button>
      ) : null}
      {!canAnswer && open.length > 0 ? (
        <p className="text-sm text-muted">Chỉ trả lời được khi lô ở trạng thái “Cần BA bổ sung” hoặc “Cần người xử lý”.</p>
      ) : null}
    </form>
  );
}
