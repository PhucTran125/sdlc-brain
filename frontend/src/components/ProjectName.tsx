"use client";

import { Pencil } from "lucide-react";
import { useState } from "react";
import { api, problemText, type Project } from "@/lib/api";
import { Button } from "./ui/Button";
import { Dialog } from "./ui/Dialog";
import { Alert } from "./ui/Feedback";
import { Field, Input } from "./ui/Field";

export function RenameProject({ project, onSaved }: { project: Project; onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(project.name);
  const [error, setError] = useState<string | null>(null);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { error: err } = await api.PUT("/api/projects/{project_id}", { params: { path: { project_id: project.id } }, body: { name } });
    if (err) return setError(problemText(err));
    setOpen(false);
    onSaved();
  }

  return (
    <>
      <Button variant="secondary" onClick={() => { setName(project.name); setError(null); setOpen(true); }}><Pencil aria-hidden className="size-4" />Đổi tên</Button>
      <Dialog open={open} title="Đổi tên dự án" onClose={() => setOpen(false)}>
        <form onSubmit={save} className="space-y-4">
          <Alert message={error} />
          <Field id="doi-ten-du-an" label="Tên dự án">
            <Input id="doi-ten-du-an" required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <div className="flex justify-end"><Button type="submit">Lưu tên</Button></div>
        </form>
      </Dialog>
    </>
  );
}
