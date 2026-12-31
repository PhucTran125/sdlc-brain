"use client";

import { Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, problemText, type Project } from "@/lib/api";
import { useGitToken } from "@/lib/useGitToken";
import { useMe } from "../AuthGate";
import { NeedToken } from "../git/NeedToken";
import { Button } from "../ui/Button";
import { Alert, Notice } from "../ui/Feedback";
import { Field, Input } from "../ui/Field";

export function BatchForm({ project, picked }: { project: Project; picked: number[] }) {
  const router = useRouter();
  const noAi = useMe()?.ai_mode === "none";
  const { missing } = useGitToken(project);
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { data: created, error: err } = await api.POST("/api/projects/{project_id}/submissions", {
      params: { path: { project_id: project.id } },
      body: { title, raw_ids: picked },
    });
    if (err || !created) return setError(problemText(err));
    router.push(`/submissions/${created.id}`);
  }

  return (
    <>
      <Alert message={error} />
      <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={submit}>
        <Field id="tieu-de-lo" label="Tên lô chuẩn hóa" className="min-w-64 flex-1">
          <Input id="tieu-de-lo" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
        </Field>
        <Button type="submit" disabled={picked.length === 0 || noAi || missing}>
          <Play aria-hidden className="size-4" />
          Chuẩn hóa {picked.length} file
        </Button>
      </form>
      {missing && !noAi ? <div className="mt-3"><NeedToken project={project} back={`/projects/${project.id}`} /></div> : null}
      {noAi ? (
        <Notice kind="info">Chưa chuẩn hóa được ở đây: máy chủ không dùng AI chung, còn cách chạy bằng agent của bạn sẽ có ở bản sau. Tài liệu tải lên vẫn được giữ.</Notice>
      ) : null}
    </>
  );
}
