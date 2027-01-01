"use client";

import { Activity, Coins, Gauge, Repeat, UserRound } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { StatusBadge, VerdictBadge } from "@/components/Badge";
import { CompareView } from "@/components/Compare";
import { FindingsView } from "@/components/Findings";
import { NotFound } from "@/components/NotFound";
import { QuestionsView } from "@/components/Questions";
import { ReviewPanel } from "@/components/ReviewPanel";
import { Card, PageHead } from "@/components/ui/Card";
import { Alert, Skeleton, Spinner } from "@/components/ui/Feedback";
import { Tabs } from "@/components/ui/Tabs";
import type { Compare, Project, Question, Submission } from "@/lib/api";
import { useSubmission } from "@/lib/useSubmission";
import { money, TERMINAL } from "@/lib/text";

type TabKey = "doi-chieu" | "guard" | "cau-hoi";

function Stat({ icon: Icon, label, children }: { icon: typeof Activity; label: string; children: ReactNode }) {
  return (
    <Card className="p-4">
      <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-muted">
        <Icon aria-hidden className="size-4" />
        {label}
      </p>
      <div className="mt-2 text-sm">{children}</div>
    </Card>
  );
}

type PanelProps = {
  tab: TabKey;
  submission: Submission;
  project: Project;
  compare: Compare | null;
  questions: Question[];
  segment: string | null;
  item: string | null;
  reload: () => void;
  onSegment: (id: string | null) => void;
  onItem: (id: string | null) => void;
  showSegment: (id: string) => void;
};

function Panel({ tab, submission, project, compare, questions, segment, item, reload, onSegment, onItem, showSegment }: PanelProps) {
  if (tab === "guard") return <FindingsView findings={compare?.findings ?? []} onSegment={showSegment} />;
  if (tab === "cau-hoi") {
    return <QuestionsView submission={submission} project={project} questions={questions} onSent={reload} onSegment={showSegment} />;
  }
  if (!compare) return <p className="text-sm text-muted">Chưa có kết quả chuẩn hóa.</p>;
  return <CompareView data={compare} segment={segment} item={item} onSegment={onSegment} onItem={onItem} />;
}

function Stats({ submission }: { submission: Submission }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5" aria-live="polite">
      <Stat icon={Activity} label="Trạng thái"><StatusBadge status={submission.status} /></Stat>
      <Stat icon={Gauge} label="Kết luận guard"><VerdictBadge verdict={submission.verdict} /></Stat>
      <Stat icon={Repeat} label="Vòng chuẩn hóa">Vòng {submission.round}</Stat>
      <Stat icon={UserRound} label="Người tạo">{submission.created_by_name}</Stat>
      <Stat icon={Coins} label="Chi phí">
        {money(submission.cost_usd)}
        <span className="block text-xs text-muted">Token vào/ra: {submission.tokens_in}/{submission.tokens_out}</span>
      </Stat>
    </div>
  );
}

export default function SubmissionPage() {
  const id = Number(useParams<{ id: string }>().id);
  const { submission, project, compare, questions, error, reload } = useSubmission(id);
  const [tab, setTab] = useState<TabKey>("doi-chieu");
  const [segment, setSegment] = useState<string | null>(null);
  const [item, setItem] = useState<string | null>(null);

  useEffect(() => {
    document.title = submission ? `${submission.title} - SDLC Brain` : "SDLC Brain";
  }, [submission]);

  if (!submission || !project) {
    if (error) return <NotFound what="lô" />;
    return (
      <>
        <Spinner />
        <Skeleton className="mt-4 h-40" />
      </>
    );
  }

  const running = !TERMINAL.has(submission.status);
  const openQuestions = questions.filter((q) => q.state === "open").length;
  const showSegment = (seg: string) => { setSegment(seg); setItem(null); setTab("doi-chieu"); };

  return (
    <div className="space-y-6">
      <PageHead
        title={submission.title}
        eyebrow={
          <Link className="text-primary underline underline-offset-2" href={`/projects/${project.id}`}>{project.name}</Link>
        }
      />
      <Alert message={error} />
      <Stats submission={submission} />
      {running ? <Spinner label="Đang xử lý, trang tự cập nhật..." /> : null}
      <ReviewPanel submission={submission} project={project} items={compare?.items.length ?? 0} onChanged={reload} />
      <div>
        <Tabs
          label="Nội dung lô"
          value={tab}
          onChange={setTab}
          tabs={[
            { key: "doi-chieu", label: "Đối chiếu hai bên" },
            { key: "guard", label: "Báo cáo guard" },
            { key: "cau-hoi", label: `Câu hỏi cho BA (${openQuestions})` },
          ]}
        />
        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          <Panel {...{ tab, submission, project, compare, questions, segment, item, reload }} onSegment={setSegment} onItem={setItem} showSegment={showSegment} />
        </div>
      </div>
    </div>
  );
}
