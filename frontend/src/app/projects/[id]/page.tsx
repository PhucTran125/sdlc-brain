"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { Alert, StatusBadge, VerdictBadge } from "@/components/Badge";
import { GitSettings } from "@/components/GitSettings";
import { Upload } from "@/components/Upload";
import { api, problemText, type RawItem, type Submission, unwrap } from "@/lib/api";
import { usePolled } from "@/lib/usePolled";
import { money } from "@/lib/text";

export default function ProjectPage() {
  const projectId = Number(useParams<{ id: string }>().id);
  const router = useRouter();
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const fetchAll = useCallback(async () => {
    const path = { params: { path: { project_id: projectId } } };
    const [raws, subs] = await Promise.all([
      unwrap(api.GET("/api/projects/{project_id}/raws", path)),
      unwrap(api.GET("/api/projects/{project_id}/submissions", path)),
    ]);
    return { raws, subs };
  }, [projectId]);
  const { data, error: loadError, reload } = usePolled(fetchAll, 5000);
  const raws: RawItem[] = data?.raws ?? [];
  const subs: Submission[] = data?.subs ?? [];

  function toggle(id: number) {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { data, error: err } = await api.POST("/api/projects/{project_id}/submissions", {
      params: { path: { project_id: projectId } },
      body: { title, raw_ids: Array.from(picked) },
    });
    if (err || !data) return setError(problemText(err));
    router.push(`/submissions/${data.id}`);
  }

  return (
    <>
      <h1>Hộp tiếp nhận</h1>
      <Alert message={error ?? loadError} />
      <Upload
        projectId={projectId}
        onDone={(items) => {
          setPicked(new Set([...picked, ...items.filter((i) => i.parse_status === "ok").map((i) => i.id)]));
          reload();
        }}
      />
      <section aria-labelledby="ds-file" className="card">
        <h2 id="ds-file">File đã tải lên</h2>
        {raws.length === 0 ? <p className="muted">Chưa có file.</p> : (
          <table>
            <caption className="vh">Danh sách file thô</caption>
            <thead><tr><th scope="col">Chọn</th><th scope="col">Tên file</th><th scope="col">Loại</th><th scope="col">Hạng nguồn</th><th scope="col">Đọc</th></tr></thead>
            <tbody>
              {raws.map((r) => (
                <tr key={r.id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Chọn ${r.filename}`}
                      checked={picked.has(r.id)}
                      disabled={r.parse_status !== "ok"}
                      onChange={() => toggle(r.id)}
                    />
                  </td>
                  <td>{r.filename}</td>
                  <td>{r.kind}</td>
                  <td>{r.source_rank}</td>
                  <td>{r.parse_status === "ok" ? "Đã đọc" : `Không đọc được: ${r.parse_error ?? ""}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <form className="row" onSubmit={submit}>
          <div>
            <label htmlFor="tieu-de-lo">Tên lô chuẩn hóa</label>
            <input id="tieu-de-lo" type="text" required value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <button type="submit" disabled={picked.size === 0}>Chuẩn hóa {picked.size} file</button>
        </form>
      </section>
      <section aria-labelledby="ds-lo">
        <h2 id="ds-lo">Các lô chuẩn hóa</h2>
        {subs.length === 0 ? <p className="muted">Chưa có lô nào.</p> : (
          <table>
            <caption className="vh">Danh sách lô</caption>
            <thead><tr><th scope="col">Lô</th><th scope="col">Trạng thái</th><th scope="col">Kết luận guard</th><th scope="col">Vòng</th><th scope="col">Chi phí</th></tr></thead>
            <tbody>
              {subs.map((s) => (
                <tr key={s.id}>
                  <td><Link href={`/submissions/${s.id}`}>{s.title}</Link></td>
                  <td><StatusBadge status={s.status} /></td>
                  <td><VerdictBadge verdict={s.verdict} /></td>
                  <td>{s.round}</td>
                  <td>{money(s.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <GitSettings projectId={projectId} />
    </>
  );
}
