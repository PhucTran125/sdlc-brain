"use client";

import { useState } from "react";
import { api, type Member, problemText, type RoleGuide } from "@/lib/api";
import type { Role } from "@/lib/permissions";
import { Pill } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Confirm } from "../ui/Confirm";
import { Table, Td, Th } from "../ui/Table";
import { RolePicker } from "./RolePicker";

type Props = { projectId: number; guide: RoleGuide; members: Member[]; canEdit: boolean; onChanged: () => void };
type DialogProps = { projectId: number; guide: RoleGuide; asked: Asked; onClose: () => void; onChanged: () => void };
type Asked = { kind: "roles" | "remove"; member: Member };

function MemberDialog({ projectId, guide, asked, onClose, onChanged }: DialogProps) {
  const [roles, setRoles] = useState<Role[]>(asked.member.roles);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const removing = asked.kind === "remove";
  const action = removing ? "Gỡ khỏi dự án" : "Lưu vai trò";

  async function apply() {
    const path = { params: { path: { project_id: projectId, account_id: asked.member.account_id } } };
    setBusy(true);
    const { error: err } = removing
      ? await api.DELETE("/api/projects/{project_id}/members/{account_id}", path)
      : await api.PUT("/api/projects/{project_id}/members/{account_id}", { ...path, body: { roles } });
    setBusy(false);
    if (err) return setError(problemText(err));
    onClose();
    onChanged();
  }

  return (
    <Confirm open title={removing ? "Gỡ khỏi dự án" : "Đổi vai trò"} action={action} danger={removing} busy={busy || roles.length === 0} error={error} onConfirm={() => void apply()} onClose={onClose}>
      <p className="font-medium">{asked.member.name} ({asked.member.code})</p>
      {removing ? (
        <p>Người này không còn thấy dự án ngay lập tức. Những gì họ đã làm vẫn giữ nguyên.</p>
      ) : (
        <RolePicker idPrefix="doi-vai-tro" label="Vai trò" roles={guide.roles} chosen={roles} onChange={setRoles} />
      )}
    </Confirm>
  );
}

function Actions({ member, onAsk }: { member: Member; onAsk: (asked: Asked) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {member.is_active ? (
        <Button size="sm" variant="secondary" aria-label={`Đổi vai trò của ${member.name}`} onClick={() => onAsk({ kind: "roles", member })}>Đổi vai trò</Button>
      ) : null}
      <Button size="sm" variant="danger" aria-label={`Gỡ ${member.name} khỏi dự án`} onClick={() => onAsk({ kind: "remove", member })}>Gỡ</Button>
    </div>
  );
}

export function MemberTable({ projectId, guide, members, canEdit, onChanged }: Props) {
  const [asked, setAsked] = useState<Asked | null>(null);
  const nameOf = (key: Role) => guide.roles.find((r) => r.key === key)?.name ?? key;
  return (
    <>
      <Table caption="Thành viên dự án" className="min-w-[44rem]">
        <thead><tr><Th>Mã nhân viên</Th><Th>Họ tên</Th><Th>Vai trò</Th>{canEdit ? <Th>Thao tác</Th> : null}</tr></thead>
        <tbody>
          {members.map((m) => (
            <tr key={m.account_id}>
              <Td className="font-mono">{m.code}</Td>
              <Td className="font-medium">{m.name} {m.is_active ? null : <Pill tone="bad">Đã khóa</Pill>}</Td>
              <Td><div className="flex flex-wrap gap-1.5">{m.roles.map((r) => <Pill key={r} tone="info">{nameOf(r)}</Pill>)}</div></Td>
              {canEdit ? <Td><Actions member={m} onAsk={setAsked} /></Td> : null}
            </tr>
          ))}
        </tbody>
      </Table>
      {asked ? <MemberDialog projectId={projectId} guide={guide} asked={asked} onClose={() => setAsked(null)} onChanged={onChanged} /> : null}
    </>
  );
}
