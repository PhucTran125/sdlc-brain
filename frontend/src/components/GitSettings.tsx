"use client";

import { useState } from "react";
import { Alert } from "./Badge";
import { api, problemText } from "@/lib/api";

export function GitSettings({ projectId }: { projectId: number }) {
  const [host, setHost] = useState<"none" | "gitlab" | "github">("github");
  const [project, setProject] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    const { error: err } = await api.PUT("/api/projects/{project_id}/git", {
      params: { path: { project_id: projectId } },
      body: { git_host: host, git_project: host === "none" ? null : project },
    });
    if (err) return setError(problemText(err));
    setSaved(true);
  }

  return (
    <section aria-labelledby="git-tieu-de" className="card">
      <h2 id="git-tieu-de">Kho tri thức trên Git</h2>
      <Alert message={error} />
      <form className="row" onSubmit={save}>
        <div>
          <label htmlFor="git-host">Git host</label>
          <select id="git-host" value={host} onChange={(e) => setHost(e.target.value as typeof host)}>
            <option value="none">Chưa cấu hình</option>
            <option value="gitlab">GitLab</option>
            <option value="github">GitHub</option>
          </select>
        </div>
        <div>
          <label htmlFor="git-project">Dự án (ví dụ nhom/kb-tri-thuc)</label>
          <input id="git-project" type="text" disabled={host === "none"} value={project} onChange={(e) => setProject(e.target.value)} />
        </div>
        <button type="submit">Lưu</button>
      </form>
      {saved ? <p role="status">Đã lưu cấu hình Git.</p> : null}
      <p className="muted">Token truy cập đặt qua biến môi trường của máy chủ, không nhập ở đây.</p>
    </section>
  );
}
