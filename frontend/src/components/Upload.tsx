"use client";

import clsx from "clsx";
import { FileUp, StickyNote } from "lucide-react";
import { useRef, useState } from "react";
import { api, problemText, type RawItem, uploadFiles } from "@/lib/api";
import { Button } from "./ui/Button";
import { Card, CardHead } from "./ui/Card";
import { Alert } from "./ui/Feedback";
import { Field, Input, Textarea } from "./ui/Field";

type Props = { projectId: number; onDone: (items: RawItem[]) => void };

export function Upload({ projectId, onDone }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");

  async function send(files: File[]) {
    if (files.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      onDone(await uploadFiles(projectId, files));
    } catch (e) {
      setError(problemText(e instanceof Error ? { detail: e.message } : e));
    } finally {
      setBusy(false);
    }
  }

  async function paste(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { data, error: err } = await api.POST("/api/projects/{project_id}/notes", {
      params: { path: { project_id: projectId } },
      body: { title, text },
    });
    if (err || !data) return setError(problemText(err));
    setTitle("");
    setText("");
    onDone([data]);
  }

  return (
    <Card aria-labelledby="tai-len">
      <CardHead id="tai-len" title="Thêm tài liệu" hint="File được lưu nguyên bản, không bị sửa." />
      <Alert message={error} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div
          className={clsx(
            "flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-8 text-center transition-colors",
            over ? "border-primary bg-info-bg" : "border-line bg-surface-2",
          )}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); void send(Array.from(e.dataTransfer.files)); }}
        >
          <FileUp aria-hidden className="size-8 text-primary" />
          <p className="text-sm">Kéo thả file vào đây (md, txt, docx, pdf, json, yaml, png, jpg)</p>
          <label htmlFor="chon-file" className="sr-only">Chọn file</label>
          <input
            id="chon-file"
            ref={input}
            type="file"
            multiple
            disabled={busy}
            className="max-w-full text-sm file:mr-3 file:cursor-pointer file:rounded-lg file:border file:border-line file:bg-surface file:px-3 file:py-1.5 file:text-sm"
            onChange={(e) => void send(Array.from(e.target.files ?? []))}
          />
          {busy ? <p role="status" className="text-sm text-muted">Đang tải lên...</p> : null}
        </div>
        <form onSubmit={paste} aria-label="Dán ghi chú" className="space-y-3">
          <p className="flex items-center gap-2 text-sm font-medium">
            <StickyNote aria-hidden className="size-4 text-primary" />
            Hoặc dán ghi chú
          </p>
          <Field id="tieu-de-ghi-chu" label="Tiêu đề ghi chú">
            <Input id="tieu-de-ghi-chu" required maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field id="noi-dung-ghi-chu" label="Nội dung">
            <Textarea id="noi-dung-ghi-chu" required rows={4} value={text} onChange={(e) => setText(e.target.value)} />
          </Field>
          <Button type="submit" variant="secondary">Lưu ghi chú</Button>
        </form>
      </div>
    </Card>
  );
}
