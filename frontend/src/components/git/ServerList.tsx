"use client";

import { GitBranch, Plus } from "lucide-react";
import { useState } from "react";
import { api, type GitServer, problemText, unwrap } from "@/lib/api";
import { usePolled } from "@/lib/usePolled";
import { Button } from "../ui/Button";
import { Card, CardHead } from "../ui/Card";
import { Confirm } from "../ui/Confirm";
import { Alert, Empty, Skeleton } from "../ui/Feedback";
import { Field, Input, Select } from "../ui/Field";
import { Table, Td, Th } from "../ui/Table";

type Kind = GitServer["kind"];
const fetchServers = () => unwrap(api.GET("/api/git-servers"));
const EXAMPLE: Record<Kind, string> = { gitlab: "https://gitlab.com", github: "https://api.github.com" };

function AddServer({ onAdded }: { onAdded: () => void }) {
  const [kind, setKind] = useState<Kind>("gitlab");
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function add(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { error: err } = await api.POST("/api/git-servers", { body: { kind, name, base_url: url } });
    if (err) return setError(problemText(err));
    setName("");
    setUrl("");
    onAdded();
  }

  return (
    <Card aria-labelledby="them-may-chu">
      <CardHead id="them-may-chu" title="Thêm máy chủ" hint="Kiểm kỹ địa chỉ: token của mọi người sẽ được gửi tới đây, và địa chỉ không sửa được sau khi lưu." />
      <Alert message={error} />
      <form onSubmit={add} className="grid gap-3 sm:grid-cols-[9rem_1fr_1.5fr_auto] sm:items-end">
        <Field id="mc-loai" label="Loại">
          <Select id="mc-loai" value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
            <option value="gitlab">GitLab</option>
            <option value="github">GitHub</option>
          </Select>
        </Field>
        <Field id="mc-ten" label="Tên hiển thị">
          <Input id="mc-ten" required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field id="mc-dia-chi" label={`Địa chỉ (ví dụ ${EXAMPLE[kind]})`}>
          <Input id="mc-dia-chi" required type="url" maxLength={300} value={url} onChange={(e) => setUrl(e.target.value)} />
        </Field>
        <Button type="submit"><Plus aria-hidden className="size-4" />Thêm</Button>
      </form>
    </Card>
  );
}

export function ServerList() {
  const { data, error: loadError, reload } = usePolled(fetchServers);
  const [asked, setAsked] = useState<GitServer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function remove() {
    if (!asked) return;
    setBusy(true);
    const { error: err } = await api.DELETE("/api/git-servers/{server_id}", { params: { path: { server_id: asked.id } } });
    setBusy(false);
    if (err) return setError(problemText(err));
    setAsked(null);
    reload();
  }

  return (
    <div className="space-y-6">
      <Alert message={loadError} />
      {data === null ? <Skeleton className="h-24" /> : data.length === 0 ? (
        <Empty icon={GitBranch} title="Chưa có máy chủ Git nào">Thêm GitLab của công ty ở dưới để các dự án mở MR và merge được.</Empty>
      ) : (
        <Table caption="Danh sách máy chủ Git">
          <thead><tr><Th>Tên</Th><Th>Loại</Th><Th>Địa chỉ</Th><Th>Thao tác</Th></tr></thead>
          <tbody>
            {data.map((server) => (
              <tr key={server.id}>
                <Td className="font-medium">{server.name}</Td>
                <Td>{server.kind === "gitlab" ? "GitLab" : "GitHub"}</Td>
                <Td className="font-mono text-xs">{server.base_url}</Td>
                <Td><Button size="sm" variant="danger" aria-label={`Xóa ${server.name}`} onClick={() => { setError(null); setAsked(server); }}>Xóa</Button></Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
      <AddServer onAdded={reload} />
      <Confirm open={asked !== null} title="Xóa máy chủ Git" action="Xóa máy chủ" danger busy={busy} error={error} onConfirm={() => void remove()} onClose={() => setAsked(null)}>
        <p className="font-medium">{asked?.name} ({asked?.base_url})</p>
        <p>Token mọi người đã nhập cho máy chủ này cũng bị xóa. Còn dự án đang dùng thì không xóa được.</p>
      </Confirm>
    </div>
  );
}
