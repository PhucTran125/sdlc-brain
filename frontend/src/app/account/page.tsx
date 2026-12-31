"use client";

import { useState } from "react";
import { PasswordForm } from "@/components/auth/PasswordForm";
import { useMe } from "@/components/AuthGate";
import { MyTokens } from "@/components/git/MyTokens";
import { Card, CardHead, PageHead } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Feedback";

export default function AccountPage() {
  const me = useMe();
  const [saved, setSaved] = useState(false);
  if (!me) return null;
  return (
    <div className="space-y-6">
      <PageHead title="Tài khoản của tôi" hint={`${me.name}, mã nhân viên ${me.code}${me.is_admin ? ", quản trị hệ thống" : ""}`} />
      <MyTokens />
      {me.auth_mode === "password" ? (
        <Card aria-labelledby="doi-mat-khau" className="max-w-xl">
          <CardHead id="doi-mat-khau" title="Đổi mật khẩu" hint="Đổi xong thì mọi máy khác đang đăng nhập bằng tài khoản này sẽ bị đăng xuất." />
          {saved ? <Notice kind="ok" live>Đã đổi mật khẩu.</Notice> : null}
          <PasswordForm code={me.code} currentLabel="Mật khẩu hiện tại" onChanged={() => setSaved(true)} />
        </Card>
      ) : null}
    </div>
  );
}
