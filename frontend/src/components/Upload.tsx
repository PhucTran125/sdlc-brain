"use client";

import { useRef, useState } from "react";
import { Alert } from "./Badge";
import { api, problemText, type RawItem, uploadFiles } from "@/lib/api";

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
    <section aria-labelledby="tai-len" className="card">
      <h2 id="tai-len">Thêm tài liệu</h2>
      <Alert message={error} />
      <div
        className={`dropzone${over ? " over" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); void send(Array.from(e.dataTransfer.files)); }}
      >
        <p>Kéo thả file vào đây (md, txt, docx, pdf, json, yaml, png, jpg) hoặc chọn từ máy.</p>
        <label htmlFor="chon-file" className="vh">Chọn file</label>
        <input
          id="chon-file"
          ref={input}
          type="file"
          multiple
          disabled={busy}
          onChange={(e) => void send(Array.from(e.target.files ?? []))}
        />
        {busy ? <p role="status">Đang tải lên...</p> : null}
      </div>
      <form onSubmit={paste} aria-label="Dán ghi chú">
        <h3>Hoặc dán ghi chú</h3>
        <label htmlFor="tieu-de-ghi-chu">Tiêu đề ghi chú</label>
        <input id="tieu-de-ghi-chu" type="text" required value={title} onChange={(e) => setTitle(e.target.value)} />
        <label htmlFor="noi-dung-ghi-chu">Nội dung</label>
        <textarea id="noi-dung-ghi-chu" required rows={5} value={text} onChange={(e) => setText(e.target.value)} />
        <p><button type="submit">Lưu ghi chú</button></p>
      </form>
    </section>
  );
}
