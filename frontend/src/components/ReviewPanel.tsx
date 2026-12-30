"use client";

import { ExternalLink, GitPullRequest, RefreshCw, RotateCcw } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api, problemText, type Project, type Submission } from "@/lib/api";
import { Button } from "./ui/Button";
import { Card, CardHead } from "./ui/Card";
import { Alert, Notice } from "./ui/Feedback";

type Props = { submission: Submission; project: Project; onChanged: () => void };
type Action = "merge-request" | "sync-review" | "retry";

export function ReviewPanel({ submission, project, onChanged }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(action: Action) {
    setError(null);
    setBusy(true);
    const { error: err } = await api.POST(`/api/submissions/{submission_id}/${action}`, {
      params: { path: { submission_id: submission.id } },
    });
    setBusy(false);
    if (err) return setError(problemText(err));
    onChanged();
  }

  return (
    <Card aria-labelledby="mr-tieu-de">
      <CardHead id="mr-tieu-de" title="Merge request" hint="BA duyệt nội dung trên Git trước khi vào kho tri thức." />
      <Alert message={error} />
      {submission.mr_url ? (
        <div className="flex flex-wrap items-center gap-3">
          <a
            className="inline-flex items-center gap-1.5 text-sm font-medium text-primary underline-offset-2 hover:underline"
            href={submission.mr_url}
            rel="noreferrer noopener"
            target="_blank"
          >
            <ExternalLink aria-hidden className="size-4" />
            {submission.mr_url}
          </a>
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void run("sync-review")}>
            <RefreshCw aria-hidden className="size-4" />
            Cập nhật trạng thái
          </Button>
        </div>
      ) : ["passed", "warned"].includes(submission.status) && project.git_host === "none" ? (
        <p className="text-sm">
          Dự án chưa có kho tri thức trên Git nên chưa mở được MR.{" "}
          <Link className="font-medium text-primary underline underline-offset-2" href={`/projects/${project.id}#kho-git`}>
            Cài kho Git
          </Link>
        </p>
      ) : ["passed", "warned"].includes(submission.status) ? (
        <Button disabled={busy} onClick={() => void run("merge-request")}>
          <GitPullRequest aria-hidden className="size-4" />
          Mở MR để BA duyệt trên Git
        </Button>
      ) : submission.status === "error" ? (
        <div className="flex flex-wrap items-center gap-3">
          <Notice kind="error" className="my-0 flex-1">Lô bị lỗi: {submission.error}</Notice>
          <Button disabled={busy} onClick={() => void run("retry")}>
            <RotateCcw aria-hidden className="size-4" />
            Chạy lại
          </Button>
        </div>
      ) : (
        <p className="text-sm text-muted">Chỉ mở được MR khi guard cho kết quả Đạt hoặc Đạt có cảnh báo.</p>
      )}
    </Card>
  );
}
