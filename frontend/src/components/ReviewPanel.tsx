"use client";

import { useState } from "react";
import { Alert } from "./Badge";
import { api, problemText, type Submission } from "@/lib/api";

type Props = { submission: Submission; onChanged: () => void };

export function ReviewPanel({ submission, onChanged }: Props) {
  const [error, setError] = useState<string | null>(null);
  const path = { params: { path: { submission_id: submission.id } } };

  async function open() {
    setError(null);
    const { error: err } = await api.POST("/api/submissions/{submission_id}/merge-request", path);
    if (err) return setError(problemText(err));
    onChanged();
  }

  async function sync() {
    setError(null);
    const { error: err } = await api.POST("/api/submissions/{submission_id}/sync-review", path);
    if (err) return setError(problemText(err));
    onChanged();
  }

  async function retry() {
    setError(null);
    const { error: err } = await api.POST("/api/submissions/{submission_id}/retry", path);
    if (err) return setError(problemText(err));
    onChanged();
  }

  return (
    <section aria-labelledby="mr-tieu-de" className="card">
      <h2 id="mr-tieu-de">Merge request</h2>
      <Alert message={error} />
      {submission.mr_url ? (
        <p>
          Đã mở: <a href={submission.mr_url} rel="noreferrer noopener" target="_blank">{submission.mr_url}</a>{" "}
          <button type="button" className="secondary" onClick={sync}>Cập nhật trạng thái</button>
        </p>
      ) : ["passed", "warned"].includes(submission.status) ? (
        <p>
          <button type="button" onClick={open}>Mở MR để BA duyệt trên Git</button>
        </p>
      ) : submission.status === "error" ? (
        <p>
          Lô bị lỗi: {submission.error}{" "}
          <button type="button" onClick={retry}>Chạy lại</button>
        </p>
      ) : (
        <p className="muted">Chỉ mở được MR khi guard cho kết quả Đạt hoặc Đạt có cảnh báo.</p>
      )}
    </section>
  );
}
