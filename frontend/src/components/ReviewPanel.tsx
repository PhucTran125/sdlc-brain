"use client";

import { ExternalLink, GitMerge, GitPullRequest, RefreshCw, RotateCcw, Undo2 } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { api, problemText, type Project, type Submission } from "@/lib/api";
import { can, reasonFor, type ReviewStep, reviewStep } from "@/lib/permissions";
import { dateText } from "@/lib/text";
import { useGitToken } from "@/lib/useGitToken";
import { useMe } from "./AuthGate";
import { NeedToken } from "./git/NeedToken";
import { Button } from "./ui/Button";
import { Card, CardHead } from "./ui/Card";
import { Confirm } from "./ui/Confirm";
import { Alert, Notice, Spinner } from "./ui/Feedback";

type Props = { submission: Submission; project: Project; items: number; onChanged: () => void };
type Action = "merge-request" | "sync-review" | "retry" | "merge" | "withdraw";

const LINK = "font-medium text-primary underline underline-offset-2";

function Say({ children }: { children: ReactNode }) {
  return <p className="text-sm">{children}</p>;
}

function Merged({ submission, project }: { submission: Submission; project: Project }) {
  const who = submission.merged_by_name ? ` bởi ${submission.merged_by_name}` : " trên Git";
  const when = submission.merged_at ? `, ${dateText(submission.merged_at)}` : "";
  return <Notice kind="ok" className="my-0">Đã merge vào {project.git_project ?? "kho"}{who}{when}.</Notice>;
}

type StepProps = { step: ReviewStep; submission: Submission; project: Project; busy: boolean; onRun: (action: Action) => void; onAsk: () => void };

function Failed({ submission, project, busy, onRun }: StepProps) {
  const noAi = useMe()?.ai_mode === "none";
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Notice kind="error" className="my-0 flex-1">Lô bị lỗi: {submission.error}</Notice>
      {can(project, "kb.propose") ? (
        <Button disabled={busy || noAi} onClick={() => onRun("retry")}><RotateCcw aria-hidden className="size-4" />Chạy lại</Button>
      ) : null}
    </div>
  );
}

const STEPS: Record<ReviewStep, (props: StepProps) => ReactNode> = {
  "not-ready": () => <p className="text-sm text-muted">Chỉ mở được MR khi guard cho kết quả Đạt hoặc Đạt có cảnh báo.</p>,
  failed: (props) => <Failed {...props} />,
  "need-repo": ({ project }) => (
    <Say>
      Dự án chưa có kho tri thức trên Git nên chưa mở được MR.{" "}
      {can(project, "project.configure") ? <Link className={LINK} href={`/projects/${project.id}#kho-git`}>Cài kho Git</Link> : "Nhờ quản trị dự án cấu hình kho."}
    </Say>
  ),
  "need-token": ({ project, submission }) => <NeedToken project={project} back={`/submissions/${submission.id}`} />,
  open: ({ busy, onRun }) => (
    <div className="flex flex-wrap items-center gap-3">
      <Button disabled={busy} onClick={() => onRun("merge-request")}><GitPullRequest aria-hidden className="size-4" />Mở MR đề xuất</Button>
      <p className="text-sm text-muted">BA, Tech lead hoặc Dev leader sẽ duyệt và merge.</p>
    </div>
  ),
  "wait-open": () => <Say>Lô đã đạt, chờ người có quyền mở MR đề xuất. {reasonFor("kb.propose")}</Say>,
  opening: () => <Spinner label="Đang mở MR trên Git..." />,
  merge: ({ busy, onAsk }) => <Button disabled={busy} onClick={onAsk}><GitMerge aria-hidden className="size-4" />Duyệt và merge</Button>,
  "wait-approval": () => <Say>Chờ BA, Tech lead hoặc Dev leader duyệt.</Say>,
  merged: ({ submission, project }) => <Merged submission={submission} project={project} />,
};

type LinkProps = { submission: Submission; canSync: boolean; canWithdraw: boolean; busy: boolean; onRun: (action: Action) => void; onWithdraw: () => void };

function RequestLink({ submission, canSync, canWithdraw, busy, onRun, onWithdraw }: LinkProps) {
  if (!submission.mr_url) return null;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <a className={`inline-flex items-center gap-1.5 break-all text-sm ${LINK}`} href={submission.mr_url} rel="noreferrer noopener" target="_blank">
        <ExternalLink aria-hidden className="size-4 shrink-0" />
        {submission.mr_url}
      </a>
      {submission.status === "mr_opened" && canSync ? (
        <>
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => onRun("sync-review")}><RefreshCw aria-hidden className="size-4" />Cập nhật trạng thái</Button>
          {canWithdraw ? <Button size="sm" variant="ghost" disabled={busy} onClick={onWithdraw}><Undo2 aria-hidden className="size-4" />Rút đề xuất</Button> : null}
        </>
      ) : null}
    </div>
  );
}

export function ReviewPanel({ submission, project, items, onChanged }: Props) {
  const { token, missing } = useGitToken(project);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState<"merge" | "withdraw" | null>(null);
  const step = reviewStep({
    status: submission.status,
    hasRepo: project.git_server_id !== null,
    hasToken: !missing,
    project,
  });

  async function run(action: Action) {
    setError(null);
    setBusy(true);
    const { error: err } = await api.POST(`/api/submissions/{submission_id}/${action}`, { params: { path: { submission_id: submission.id } } });
    setBusy(false);
    if (err) return setError(problemText(err));
    setAsking(null);
    onChanged();
  }

  function ask(what: "merge" | "withdraw") {
    setError(null);
    setAsking(what);
  }

  const shared = { submission, project, busy, onRun: (action: Action) => void run(action) };
  return (
    <Card aria-labelledby="mr-tieu-de">
      <CardHead id="mr-tieu-de" title="Đưa vào kho tri thức" hint="Đề xuất bằng MR, người có quyền duyệt rồi mới vào kho." />
      {asking ? null : <Alert message={error ?? submission.mr_error} />}
      <div className="space-y-3">
        <RequestLink submission={submission} canSync={token !== undefined} canWithdraw={can(project, "kb.propose")} busy={busy} onRun={shared.onRun} onWithdraw={() => ask("withdraw")} />
        {STEPS[step]({ ...shared, step, onAsk: () => ask("merge") })}
      </div>
      <Confirm open={asking === "merge"} title="Duyệt và merge vào kho" action="Merge vào kho" busy={busy} error={error} onConfirm={() => void run("merge")} onClose={() => setAsking(null)}>
        <p>{items} mục tri thức của lô <strong>{submission.title}</strong> sẽ vào kho <strong>{project.git_project}</strong>, nhánh <strong>{project.git_base_branch}</strong>.</p>
        <p>Merge bằng tài khoản Git: <strong>{token?.username}</strong>.</p>
      </Confirm>
      <Confirm open={asking === "withdraw"} title="Rút đề xuất" action="Rút đề xuất" danger busy={busy} error={error} onConfirm={() => void run("withdraw")} onClose={() => setAsking(null)}>
        <p>MR trên Git sẽ được đóng và lô trở về trạng thái đã đạt. Kết quả chuẩn hóa vẫn giữ, có thể đề xuất lại.</p>
      </Confirm>
    </Card>
  );
}
