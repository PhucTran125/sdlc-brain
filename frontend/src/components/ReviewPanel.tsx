"use client";

import { ExternalLink, GitMerge, GitPullRequest, RefreshCw, RotateCcw } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { api, type GitToken, problemText, type Project, type Submission, unwrap } from "@/lib/api";
import { can, reasonFor, type ReviewStep, reviewStep } from "@/lib/permissions";
import { dateText } from "@/lib/text";
import { usePolled } from "@/lib/usePolled";
import { useMe } from "./AuthGate";
import { Button } from "./ui/Button";
import { Card, CardHead } from "./ui/Card";
import { Confirm } from "./ui/Confirm";
import { Alert, Notice, Spinner } from "./ui/Feedback";

type Props = { submission: Submission; project: Project; items: number; onChanged: () => void };
type Action = "merge-request" | "sync-review" | "retry" | "merge";

const LINK = "font-medium text-primary underline underline-offset-2";
const fetchTokens = () => unwrap(api.GET("/api/me/git-tokens"));

function Say({ children }: { children: ReactNode }) {
  return <p className="text-sm">{children}</p>;
}

function NeedToken({ project, submission }: { project: Project; submission: Submission }) {
  return (
    <Say>
      Bước này chạy bằng tài khoản Git của bạn. Bạn chưa nhập token cho {project.git_server_name}.{" "}
      <Link className={LINK} href={`/account?ve=/submissions/${submission.id}`}>Nhập token</Link>
    </Say>
  );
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
  "need-token": ({ project, submission }) => <NeedToken project={project} submission={submission} />,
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

function RequestLink({ submission, canSync, busy, onRun }: { submission: Submission; canSync: boolean; busy: boolean; onRun: (action: Action) => void }) {
  if (!submission.mr_url) return null;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <a className={`inline-flex items-center gap-1.5 break-all text-sm ${LINK}`} href={submission.mr_url} rel="noreferrer noopener" target="_blank">
        <ExternalLink aria-hidden className="size-4 shrink-0" />
        {submission.mr_url}
      </a>
      {submission.status === "mr_opened" && canSync ? (
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => onRun("sync-review")}><RefreshCw aria-hidden className="size-4" />Cập nhật trạng thái</Button>
      ) : null}
    </div>
  );
}

export function ReviewPanel({ submission, project, items, onChanged }: Props) {
  const { data: tokens } = usePolled<GitToken[]>(fetchTokens);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const token = tokens?.find((t) => t.server_id === project.git_server_id);
  const step = reviewStep({
    status: submission.status,
    hasRepo: project.git_server_id !== null,
    hasToken: tokens === null || token !== undefined,
    project,
  });

  async function run(action: Action) {
    setError(null);
    setBusy(true);
    const { error: err } = await api.POST(`/api/submissions/{submission_id}/${action}`, { params: { path: { submission_id: submission.id } } });
    setBusy(false);
    if (err) return setError(problemText(err));
    setAsking(false);
    onChanged();
  }

  const shared = { submission, project, busy, onRun: (action: Action) => void run(action) };
  return (
    <Card aria-labelledby="mr-tieu-de">
      <CardHead id="mr-tieu-de" title="Đưa vào kho tri thức" hint="Đề xuất bằng MR, người có quyền duyệt rồi mới vào kho." />
      {asking ? null : <Alert message={error ?? submission.mr_error} />}
      <div className="space-y-3">
        <RequestLink submission={submission} canSync={token !== undefined} busy={busy} onRun={shared.onRun} />
        {STEPS[step]({ ...shared, step, onAsk: () => { setError(null); setAsking(true); } })}
      </div>
      <Confirm open={asking} title="Duyệt và merge vào kho" action="Merge vào kho" busy={busy} error={error} onConfirm={() => void run("merge")} onClose={() => setAsking(false)}>
        <p>{items} mục tri thức của lô <strong>{submission.title}</strong> sẽ vào kho <strong>{project.git_project}</strong>, nhánh <strong>{project.git_base_branch}</strong>.</p>
        <p>Merge bằng tài khoản Git: <strong>{token?.username}</strong>.</p>
      </Confirm>
    </Card>
  );
}
