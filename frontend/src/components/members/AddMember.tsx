"use client";

import { UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type Candidate, problemText, type RoleGuide } from "@/lib/api";
import type { Role } from "@/lib/permissions";
import { Button } from "../ui/Button";
import { Card, CardHead } from "../ui/Card";
import { Alert } from "../ui/Feedback";
import { Field, Input } from "../ui/Field";
import { RolePicker } from "./RolePicker";

type Props = { projectId: number; guide: RoleGuide; members: number[]; onAdded: () => void };

export function AddMember({ projectId, guide, members, onAdded }: Props) {
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<Candidate[] | null>(null);
  const [person, setPerson] = useState<Candidate | null>(null);
  const [roles, setRoles] = useState<Role[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const text = query.trim();
    const timer = setTimeout(async () => {
      if (text.length < 2) return setFound(null);
      const { data } = await api.GET("/api/projects/{project_id}/candidates", { params: { path: { project_id: projectId }, query: { q: text } } });
      if (alive) setFound(data ?? []);
    }, 250);
    return () => { alive = false; clearTimeout(timer); };
  }, [projectId, query]);

  async function add(event: React.FormEvent) {
    event.preventDefault();
    if (!person) return;
    setError(null);
    const { error: err } = await api.PUT("/api/projects/{project_id}/members/{account_id}", {
      params: { path: { project_id: projectId, account_id: person.id } },
      body: { roles },
    });
    if (err) return setError(problemText(err));
    setPerson(null);
    setRoles([]);
    setQuery("");
    onAdded();
  }

  return (
    <Card aria-labelledby="them-thanh-vien">
      <CardHead id="them-thanh-vien" title="Thêm thành viên" hint="Tìm theo mã nhân viên hoặc tên, không cần gõ dấu." />
      <Alert message={error} />
      {person ? (
        <form onSubmit={add} className="space-y-4">
          <p className="text-sm">Thêm <strong>{person.name}</strong> ({person.code}) vào dự án.</p>
          <RolePicker idPrefix="vai-tro-moi" label="Vai trò" roles={guide.roles} chosen={roles} onChange={setRoles} />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={roles.length === 0}><UserPlus aria-hidden className="size-4" />Thêm vào dự án</Button>
            <Button variant="secondary" onClick={() => setPerson(null)}>Chọn người khác</Button>
          </div>
        </form>
      ) : (
        <>
          <Field id="tim-nguoi" label="Mã nhân viên hoặc tên" className="max-w-sm">
            <Input id="tim-nguoi" type="search" autoComplete="off" value={query} onChange={(e) => setQuery(e.target.value)} />
          </Field>
          <div aria-live="polite" className="mt-3">
            {found === null ? null : found.length === 0 ? (
              <p className="text-sm text-muted">Không thấy ai. Người chưa có tài khoản thì nhờ quản trị hệ thống tạo trước.</p>
            ) : (
              <ul className="space-y-2">
                {found.map((c) => (
                  <li key={c.id} className="flex flex-wrap items-center gap-3 text-sm">
                    <span className="font-mono">{c.code}</span>
                    <span className="flex-1 font-medium">{c.name}</span>
                    {members.includes(c.id) ? <span className="text-muted">Đã ở trong dự án</span> : (
                      <Button size="sm" variant="secondary" aria-label={`Chọn ${c.name}`} onClick={() => setPerson(c)}>Chọn</Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}
    </Card>
  );
}
