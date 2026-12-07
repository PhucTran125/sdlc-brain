"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert, StatusBadge, VerdictBadge } from "@/components/Badge";
import { CompareView } from "@/components/Compare";
import { FindingsView } from "@/components/Findings";
import { QuestionsView } from "@/components/Questions";
import { ReviewPanel } from "@/components/ReviewPanel";
import { useSubmission } from "@/lib/useSubmission";
import { money, TERMINAL } from "@/lib/text";

const TABS = [
  ["doi-chieu", "Đối chiếu hai bên"],
  ["guard", "Báo cáo guard"],
  ["cau-hoi", "Câu hỏi cho BA"],
] as const;

export default function SubmissionPage() {
  const id = Number(useParams<{ id: string }>().id);
  const { submission, compare, questions, error, reload } = useSubmission(id);
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("doi-chieu");
  const [segment, setSegment] = useState<string | null>(null);
  const [item, setItem] = useState<string | null>(null);

  useEffect(() => {
    document.title = submission ? `${submission.title} - SDLC Brain` : "SDLC Brain";
  }, [submission]);

  if (!submission) return <><Alert message={error} /><p role="status">Đang tải...</p></>;

  const running = !TERMINAL.has(submission.status);
  const showSegment = (seg: string) => { setSegment(seg); setItem(null); setTab("doi-chieu"); };

  return (
    <>
      <h1>{submission.title}</h1>
      <Alert message={error} />
      <div className="card" aria-live="polite">
        <p>
          Trạng thái: <StatusBadge status={submission.status} /> · Kết luận: <VerdictBadge verdict={submission.verdict} /> · Vòng {submission.round}
        </p>
        <p className="muted">
          Token vào/ra: {submission.tokens_in}/{submission.tokens_out} · Chi phí: {money(submission.cost_usd)}
        </p>
        {running ? <p role="status">Đang xử lý, trang tự cập nhật...</p> : null}
      </div>
      <ReviewPanel submission={submission} onChanged={reload} />
      <div className="tabs" role="tablist" aria-label="Nội dung lô">
        {TABS.map(([key, label]) => (
          <button key={key} role="tab" id={`tab-${key}`} aria-selected={tab === key} aria-controls={`panel-${key}`} type="button" onClick={() => setTab(key)}>
            {label}{key === "cau-hoi" ? ` (${questions.filter((q) => q.state === "open").length})` : ""}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "doi-chieu" ? (
          compare ? <CompareView data={compare} segment={segment} item={item} onSegment={setSegment} onItem={setItem} /> : <p className="muted">Chưa có kết quả chuẩn hóa.</p>
        ) : null}
        {tab === "guard" ? <FindingsView findings={compare?.findings ?? []} onSegment={showSegment} /> : null}
        {tab === "cau-hoi" ? <QuestionsView submission={submission} questions={questions} onSent={reload} onSegment={showSegment} /> : null}
      </div>
    </>
  );
}
