"use client";

import { FolderKanban, FolderPlus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/AuthGate";
import { Button } from "@/components/ui/Button";
import { Card, PageHead } from "@/components/ui/Card";
import { Alert, Empty, Skeleton } from "@/components/ui/Feedback";
import { Field, Input } from "@/components/ui/Field";
import { api, problemText, unwrap } from "@/lib/api";
import { dateText } from "@/lib/text";
import { usePolled } from "@/lib/usePolled";

const fetchProjects = () => unwrap(api.GET("/api/projects"));

export default function Home() {
  const isAdmin = useMe()?.is_admin ?? false;
  const { data, error: loadError, reload } = usePolled(fetchProjects);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const { error: err } = await api.POST("/api/projects", { body: { name, local_only: false } });
    setBusy(false);
    if (err) return setError(problemText(err));
    setName("");
    reload();
  }

  return (
    <>
      <PageHead title="Dự án" hint="Mỗi dự án có kho tài liệu thô, các lô chuẩn hóa và kho tri thức Git riêng." />
      <Alert message={error ?? loadError} />
      {isAdmin ? <Card className="mb-8">
        <form className="flex flex-wrap items-end gap-3" onSubmit={create}>
          <Field id="ten-du-an" label="Tên dự án mới" className="min-w-64 flex-1">
            <Input id="ten-du-an" required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Button type="submit" disabled={busy}>
            <FolderPlus aria-hidden className="size-4" />
            Tạo dự án
          </Button>
        </form>
      </Card> : null}
      {data === null ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((n) => <Skeleton key={n} className="h-28" />)}
        </div>
      ) : data.length === 0 ? (
        <Empty icon={FolderKanban} title={isAdmin ? "Chưa có dự án nào" : "Bạn chưa được thêm vào dự án nào"}>
          {isAdmin ? "Tạo dự án đầu tiên ở trên, rồi thêm thành viên cho dự án." : "Nhờ quản trị dự án thêm mã nhân viên của bạn."}
        </Empty>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.map((p) => (
            <li key={p.id}>
              <Link
                href={`/projects/${p.id}`}
                className="block h-full rounded-xl border border-line bg-surface p-5 shadow-sm transition-colors hover:border-primary"
              >
                <span className="flex items-center gap-2 font-semibold">
                  <FolderKanban aria-hidden className="size-4 text-primary" />
                  {p.name}
                </span>
                <span className="mt-2 block text-sm text-muted">Tạo {dateText(p.created_at)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
