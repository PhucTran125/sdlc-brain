"use client";

import { LogIn } from "lucide-react";
import { useState } from "react";
import { api, type Me, problemText } from "@/lib/api";
import { Button } from "../ui/Button";
import { Alert, Notice } from "../ui/Feedback";
import { Field, Input } from "../ui/Field";

type Props = { expired: boolean; onSignedIn: (me: Me) => void };

export function LoginForm({ expired, onSignedIn }: Props) {
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const { data, error: err } = await api.POST("/api/auth/login", { body: { code, password } });
    setBusy(false);
    if (data) return onSignedIn(data);
    setPassword("");
    setError(problemText(err));
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <h1 className="text-xl font-semibold">Đăng nhập SDLC Brain</h1>
      {expired && !error ? <Notice kind="info" live>Phiên làm việc đã kết thúc. Đăng nhập lại để làm tiếp, những gì đang gõ vẫn còn.</Notice> : null}
      <Alert message={error} />
      <Field id="ma-nhan-vien" label="Mã nhân viên">
        <Input id="ma-nhan-vien" required autoFocus autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={100} value={code} onChange={(e) => setCode(e.target.value)} />
      </Field>
      <Field id="mat-khau" label="Mật khẩu">
        <Input id="mat-khau" type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </Field>
      <Button type="submit" className="w-full" disabled={busy}>
        <LogIn aria-hidden className="size-4" />
        {busy ? "Đang đăng nhập..." : "Đăng nhập"}
      </Button>
      <p className="text-sm text-muted">Chưa có tài khoản hoặc quên mật khẩu thì liên hệ quản trị hệ thống.</p>
    </form>
  );
}
