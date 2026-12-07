"use client";

import { GitBranch } from "lucide-react";
import { useState } from "react";
import { api, problemText } from "@/lib/api";
import { Button } from "./ui/Button";
import { Card, CardHead } from "./ui/Card";
import { Alert, Notice } from "./ui/Feedback";
import { Field, Input, Select } from "./ui/Field";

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
    <Card aria-labelledby="git-tieu-de">
      <CardHead id="git-tieu-de" title="Kho tri thức trên Git" hint="Nơi mở MR/PR sau khi guard đạt." />
      <Alert message={error} />
      <form className="grid gap-3 sm:grid-cols-[10rem_1fr_auto] sm:items-end" onSubmit={save}>
        <Field id="git-host" label="Git host">
          <Select id="git-host" value={host} onChange={(e) => setHost(e.target.value as typeof host)}>
            <option value="none">Chưa cấu hình</option>
            <option value="github">GitHub</option>
            <option value="gitlab">GitLab</option>
          </Select>
        </Field>
        <Field id="git-project" label="Kho (ví dụ nhom/kb-tri-thuc)">
          <Input id="git-project" disabled={host === "none"} value={project} onChange={(e) => setProject(e.target.value)} />
        </Field>
        <Button type="submit">
          <GitBranch aria-hidden className="size-4" />
          Lưu
        </Button>
      </form>
      {saved ? <Notice kind="ok" live>Đã lưu cấu hình Git.</Notice> : null}
      <p className="mt-3 text-xs text-muted">Token truy cập đặt qua biến môi trường của máy chủ (KB_GIT_TOKEN), không nhập ở đây.</p>
    </Card>
  );
}
