"use client";

import { useState } from "react";
import { Alert } from "./Badge";
import { api, problemText, type Question, type Submission } from "@/lib/api";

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

  if (questions.length === 0) return <p>Không có câu hỏi mở nào.</p>;
  return (
    <form onSubmit={send}>
      <Alert message={error} />
      {questions.map((q) => (
        <div key={q.id} className="card">
          <p>
            <strong>{q.kb_id}</strong>{" "}
            {q.blocking ? <span className="badge bad">Chặn</span> : <span className="badge info">Không chặn</span>}{" "}
            {q.state === "answered" ? <span className="badge ok">Đã trả lời</span> : null}
          </p>
          <p>{q.text}</p>
          {q.asked_to ? <p className="muted">Người trả lời được: {q.asked_to}</p> : null}
          {q.segment_id ? (
            <p><button type="button" className="secondary" onClick={() => onSegment(q.segment_id ?? "")}>Xem đoạn gốc {q.segment_id}</button></p>
          ) : null}
          {q.state === "answered" ? (
            <p><strong>Trả lời:</strong> {q.answer_text}</p>
          ) : (
            <>
              <label htmlFor={`tra-loi-${q.id}`}>Câu trả lời của BA</label>
              <textarea
                id={`tra-loi-${q.id}`}
                rows={3}
                disabled={!canAnswer}
                value={answers[q.kb_id] ?? ""}
                onChange={(e) => setAnswers({ ...answers, [q.kb_id]: e.target.value })}
              />
            </>
          )}
        </div>
      ))}
      {open.length > 0 ? (
        <button type="submit" disabled={!canAnswer || Object.values(answers).every((v) => v.trim() === "")}>
          Gửi trả lời và chạy lại vòng sửa
        </button>
      ) : null}
      {!canAnswer && open.length > 0 ? <p className="muted">Chỉ trả lời được khi lô ở trạng thái “Cần BA bổ sung” hoặc “Cần người xử lý”.</p> : null}
    </form>
  );
}
