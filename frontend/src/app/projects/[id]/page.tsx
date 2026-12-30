"use client";

import { Files, Layers, Play } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { StatusBadge, VerdictBadge } from "@/components/Badge";
import { GitSettings } from "@/components/GitSettings";
import { Upload } from "@/components/Upload";
import { Button } from "@/components/ui/Button";
import { Card, CardHead, PageHead } from "@/components/ui/Card";
import { Alert, Empty, Skeleton } from "@/components/ui/Feedback";
import { Field, Input } from "@/components/ui/Field";
import { Pill } from "@/components/ui/Badge";
import { Table, Td, Th } from "@/components/ui/Table";
import { api, problemText, type RawItem, type Submission, unwrap } from "@/lib/api";
import { dateText, money } from "@/lib/text";
import { usePolled } from "@/lib/usePolled";

function RawTable({ raws, picked, onToggle }: { raws: RawItem[]; picked: Set<number>; onToggle: (id: number) => void }) {
  return (
    <Table caption="Danh sách file thô">
      <thead>
        <tr><Th>Chọn</Th><Th>Tên file</Th><Th>Loại</Th><Th>Hạng nguồn</Th><Th>Đọc</Th></tr>
      </thead>
      <tbody>
        {raws.map((r) => (
          <tr key={r.id}>
            <Td>
              <input
                type="checkbox"
                aria-label={`Chọn ${r.filename}`}
                checked={picked.has(r.id)}
                disabled={r.parse_status !== "ok"}
                onChange={() => onToggle(r.id)}
                className="size-4 cursor-pointer accent-[var(--primary)]"
              />
            </Td>
            <Td className="font-medium">{r.filename}</Td>
            <Td><Pill>{r.kind}</Pill></Td>
            <Td>{r.source_rank}</Td>
            <Td>
              {r.parse_status === "ok" ? <Pill tone="ok">Đã đọc</Pill> : <Pill tone="bad">Không đọc được: {r.parse_error ?? ""}</Pill>}
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

function SubmissionTable({ subs }: { subs: Submission[] }) {
  return (
    <Table caption="Danh sách lô">
      <thead>
        <tr><Th>Lô</Th><Th>Trạng thái</Th><Th>Kết luận guard</Th><Th>Vòng</Th><Th>Chi phí</Th><Th>Tạo lúc</Th></tr>
      </thead>
      <tbody>
        {subs.map((s) => (
          <tr key={s.id}>
            <Td><Link className="font-medium text-primary underline-offset-2 hover:underline" href={`/submissions/${s.id}`}>{s.title}</Link></Td>
            <Td><StatusBadge status={s.status} /></Td>
            <Td><VerdictBadge verdict={s.verdict} /></Td>
            <Td>{s.round}</Td>
            <Td>{money(s.cost_usd)}</Td>
            <Td className="text-muted">{dateText(s.created_at)}</Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

export default function ProjectPage() {
  const projectId = Number(useParams<{ id: string }>().id);
  const router = useRouter();
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const fetchAll = useCallback(async () => {
    const path = { params: { path: { project_id: projectId } } };
    const [project, raws, subs] = await Promise.all([
      unwrap(api.GET("/api/projects/{project_id}", path)),
      unwrap(api.GET("/api/projects/{project_id}/raws", path)),
      unwrap(api.GET("/api/projects/{project_id}/submissions", path)),
    ]);
    return { project, raws, subs };
  }, [projectId]);
  const { data, error: loadError, reload } = usePolled(fetchAll, 5000);
  const name = data?.project.name;

  useEffect(() => {
    document.title = name ? `${name} - SDLC Brain` : "SDLC Brain";
  }, [name]);

  function toggle(id: number) {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { data: created, error: err } = await api.POST("/api/projects/{project_id}/submissions", {
      params: { path: { project_id: projectId } },
      body: { title, raw_ids: Array.from(picked) },
    });
    if (err || !created) return setError(problemText(err));
    router.push(`/submissions/${created.id}`);
  }

  return (
    <div className="space-y-6">
      <PageHead eyebrow="Hộp tiếp nhận" title={name ?? "Dự án"} hint="Tải tài liệu thô lên, chọn file rồi chuẩn hóa thành mục tri thức có nguồn kiểm được." />
      <Alert message={error ?? loadError} />
      <Upload
        projectId={projectId}
        onDone={(items) => {
          setPicked(new Set([...picked, ...items.filter((i) => i.parse_status === "ok").map((i) => i.id)]));
          reload();
        }}
      />
      <Card aria-labelledby="ds-file">
        <CardHead id="ds-file" title="File đã tải lên" hint="Tick các file đưa vào một lô chuẩn hóa." />
        {data === null ? <Skeleton className="h-24" /> : data.raws.length === 0 ? (
          <Empty icon={Files} title="Chưa có file nào">Kéo thả file vào khung phía trên để bắt đầu.</Empty>
        ) : (
          <RawTable raws={data.raws} picked={picked} onToggle={toggle} />
        )}
        <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={submit}>
          <Field id="tieu-de-lo" label="Tên lô chuẩn hóa" className="min-w-64 flex-1">
            <Input id="tieu-de-lo" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Button type="submit" disabled={picked.size === 0}>
            <Play aria-hidden className="size-4" />
            Chuẩn hóa {picked.size} file
          </Button>
        </form>
      </Card>
      <Card aria-labelledby="ds-lo">
        <CardHead id="ds-lo" title="Các lô chuẩn hóa" />
        {data === null ? <Skeleton className="h-24" /> : data.subs.length === 0 ? (
          <Empty icon={Layers} title="Chưa có lô nào">Chọn file ở trên và bấm “Chuẩn hóa”.</Empty>
        ) : (
          <SubmissionTable subs={data.subs} />
        )}
      </Card>
      <div id="kho-git" className="scroll-mt-32">
        {data ? <GitSettings key={data.project.id} project={data.project} onSaved={reload} /> : <Skeleton className="h-40" />}
      </div>
    </div>
  );
}
