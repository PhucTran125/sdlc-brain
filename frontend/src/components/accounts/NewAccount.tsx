"use client";

import { useState } from "react";
import { api, problemText } from "@/lib/api";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { Alert } from "../ui/Feedback";
import { Field, Input, Switch } from "../ui/Field";
import type { Issued } from "./TemporaryPassword";

type Props = { open: boolean; onClose: () => void; onMade: (issued: Issued) => void };

export function NewAccount({ open, onClose, onMade }: Props) {
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [admin, setAdmin] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { data, error: err } = await api.POST("/api/accounts", { body: { code, name, is_admin: admin } });
    if (!data) return setError(problemText(err));
    setCode("");
    setName("");
    setAdmin(false);
    onMade({ code: data.account.code, password: data.temporary_password });
  }

  return (
    <Dialog open={open} title="Tạo tài khoản" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Alert message={error} />
        <Field id="tk-ma" label="Mã nhân viên" hint="Giữ nguyên số 0 ở đầu. Không phân biệt chữ hoa, chữ thường.">
          <Input id="tk-ma" required maxLength={50} autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} />
        </Field>
        <Field id="tk-ten" label="Họ tên">
          <Input id="tk-ten" required maxLength={200} autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Switch id="tk-quan-tri" label="Quản trị hệ thống" hint="Quản lý tài khoản, dự án và máy chủ Git. Không tự có quyền duyệt tài liệu." checked={admin} onChange={setAdmin} />
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>Thôi</Button>
          <Button type="submit">Tạo và lấy mật khẩu tạm</Button>
        </div>
      </form>
    </Dialog>
  );
}
