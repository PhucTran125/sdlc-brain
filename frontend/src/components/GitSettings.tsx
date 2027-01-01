"use client";

import { GitBranch } from "lucide-react";
import { useState } from "react";
import { api, problemText, type Project, unwrap } from "@/lib/api";
import { can, reasonFor } from "@/lib/permissions";
import { usePolled } from "@/lib/usePolled";
import { Button } from "./ui/Button";
import { Card, CardHead } from "./ui/Card";
import { Alert, Notice, Skeleton } from "./ui/Feedback";
import { Field, Input, Select } from "./ui/Field";

type Props = { project: Project; onSaved: () => void };
const fetchServers = () => unwrap(api.GET("/api/git-servers"));

function Form({ project, onSaved }: Props) {
  const { data: servers, error: loadError } = usePolled(fetchServers);
  const [server, setServer] = useState(project.git_server_id === null ? "" : String(project.git_server_id));
  const [repo, setRepo] = useState(project.git_project ?? "");
  const [branch, setBranch] = useState(project.git_base_branch);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const off = server === "";

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    const { error: err } = await api.PUT("/api/projects/{project_id}/git", {
      params: { path: { project_id: project.id } },
      body: { git_server_id: off ? null : Number(server), git_project: off ? null : repo, git_base_branch: branch },
    });
    if (err) return setError(problemText(err));
    setSaved(true);
    onSaved();
  }

  if (servers === null) return loadError ? <Alert message={loadError} /> : <Skeleton className="h-16" />;
  if (servers.length === 0) return <p className="text-sm text-muted">Hệ thống chưa có máy chủ Git nào. Nhờ quản trị hệ thống thêm trước.</p>;
  return (
    <>
      <Alert message={error} />
      <form className="grid gap-3 sm:grid-cols-[12rem_1fr_10rem_auto] sm:items-end" onSubmit={save}>
        <Field id="git-may-chu" label="Máy chủ Git">
          <Select id="git-may-chu" value={server} onChange={(e) => setServer(e.target.value)}>
            <option value="">Chưa dùng kho Git</option>
            {servers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
        </Field>
        <Field id="git-project" label="Kho (ví dụ nhom/kb-tri-thuc)">
          <Input id="git-project" required={!off} disabled={off} value={repo} onChange={(e) => setRepo(e.target.value)} />
        </Field>
        <Field id="git-nhanh" label="Nhánh gốc">
          <Input id="git-nhanh" required={!off} disabled={off} value={branch} onChange={(e) => setBranch(e.target.value)} />
        </Field>
        <Button type="submit"><GitBranch aria-hidden className="size-4" />Lưu kho</Button>
      </form>
      {saved ? <Notice kind="ok" live>Đã lưu cấu hình Git.</Notice> : null}
      <p className="mt-3 text-xs text-muted">Không cần token ở đây: mỗi người dùng token Git của mình, nhập ở trang Tài khoản của tôi.</p>
    </>
  );
}

export function GitSettings({ project, onSaved }: Props) {
  return (
    <Card aria-labelledby="git-tieu-de">
      <CardHead id="git-tieu-de" title="Kho tri thức trên Git" hint="Mỗi dự án một kho riêng. Tài liệu đã duyệt được merge vào đây." />
      {can(project, "project.configure") ? <Form project={project} onSaved={onSaved} /> : (
        <div className="text-sm">
          <p>{project.git_server_id === null ? "Dự án chưa có kho Git." : <><strong>{project.git_project}</strong> trên {project.git_server_name}, nhánh {project.git_base_branch}.</>}</p>
          <p className="mt-1 text-muted">{reasonFor("project.configure")}</p>
        </div>
      )}
    </Card>
  );
}
