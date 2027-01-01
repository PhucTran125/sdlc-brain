"use client";

import { KeyRound } from "lucide-react";
import { useState } from "react";
import { api, problemText } from "@/lib/api";
import { Button } from "../ui/Button";
import { Alert } from "../ui/Feedback";
import { Field, Input } from "../ui/Field";

type Props = { code: string; currentLabel: string; onChanged: () => void };

export function PasswordForm({ code, currentLabel, onChanged }: Props) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (next !== again) return setError("Hai lần nhập mật khẩu mới chưa giống nhau");
    setError(null);
    setBusy(true);
    const { error: err } = await api.POST("/api/auth/password", { body: { current, new: next } });
    setBusy(false);
    if (err) return setError(problemText(err));
    setCurrent("");
    setNext("");
    setAgain("");
    onChanged();
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Alert message={error} />
      <input type="text" name="username" autoComplete="username" value={code} readOnly hidden />
      <Field id="mat-khau-cu" label={currentLabel}>
        <Input id="mat-khau-cu" type="password" required autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
      </Field>
      <Field id="mat-khau-moi" label="Mật khẩu mới" hint="Ít nhất 12 ký tự, không chứa mã nhân viên. Một câu dễ nhớ là tốt nhất.">
        <Input id="mat-khau-moi" type="password" required minLength={12} maxLength={128} autoComplete="new-password" aria-describedby="mat-khau-moi-hint" value={next} onChange={(e) => setNext(e.target.value)} />
      </Field>
      <Field id="mat-khau-lai" label="Nhập lại mật khẩu mới">
        <Input id="mat-khau-lai" type="password" required autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} />
      </Field>
      <Button type="submit" disabled={busy}>
        <KeyRound aria-hidden className="size-4" />
        Đổi mật khẩu
      </Button>
    </form>
  );
}
