"use client";

import { UserPlus, Users } from "lucide-react";
import { useState } from "react";
import { AccountTable, type Change } from "@/components/accounts/AccountTable";
import { NewAccount } from "@/components/accounts/NewAccount";
import { type Issued, TemporaryPassword } from "@/components/accounts/TemporaryPassword";
import { Button } from "@/components/ui/Button";
import { PageHead } from "@/components/ui/Card";
import { Confirm } from "@/components/ui/Confirm";
import { Alert, Empty, Skeleton } from "@/components/ui/Feedback";
import { Field, Input } from "@/components/ui/Field";
import { api, type Account, problemText, unwrap } from "@/lib/api";
import { matches } from "@/lib/text";
import { usePolled } from "@/lib/usePolled";

const fetchAccounts = () => unwrap(api.GET("/api/accounts"));

const TEXT: Record<Change, { title: string; action: string; body: string; danger?: boolean }> = {
  lock: { title: "Khóa tài khoản", action: "Khóa tài khoản", danger: true, body: "Người này bị đăng xuất ngay ở mọi máy và không đăng nhập lại được. Token Git của họ bị xóa. Dữ liệu và lịch sử vẫn giữ." },
  unlock: { title: "Mở khóa tài khoản", action: "Mở khóa", body: "Người này đăng nhập lại được bằng mật khẩu cũ, nhưng phải nhập lại token Git." },
  reset: { title: "Cấp lại mật khẩu", action: "Cấp lại", danger: true, body: "Mật khẩu cũ mất tác dụng và người này bị đăng xuất ngay ở mọi máy. Token Git của họ cũng bị xóa, họ phải nhập lại. Bạn nhận một mật khẩu tạm mới." },
  "make-admin": { title: "Đặt làm quản trị hệ thống", action: "Đặt làm quản trị", body: "Người này sẽ thấy mọi dự án, quản lý được tài khoản, thành viên và máy chủ Git." },
  "drop-admin": { title: "Bỏ quyền quản trị", action: "Bỏ quyền", danger: true, body: "Người này chỉ còn thấy những dự án họ là thành viên." },
};

const PATCH: Partial<Record<Change, { is_active?: boolean; is_admin?: boolean }>> = {
  lock: { is_active: false },
  unlock: { is_active: true },
  "make-admin": { is_admin: true },
  "drop-admin": { is_admin: false },
};

export default function AccountsPage() {
  const { data, error: loadError, reload } = usePolled(fetchAccounts);
  const [query, setQuery] = useState("");
  const [making, setMaking] = useState(false);
  const [issued, setIssued] = useState<Issued | null>(null);
  const [asked, setAsked] = useState<{ change: Change; account: Account } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const shown = (data ?? []).filter((a) => matches(`${a.code} ${a.name}`, query));

  async function apply() {
    if (!asked) return;
    const { change, account } = asked;
    const path = { params: { path: { account_id: account.id } } };
    const patch = PATCH[change];
    setBusy(true);
    setError(null);
    const result = patch
      ? await api.PATCH("/api/accounts/{account_id}", { ...path, body: patch })
      : await api.POST("/api/accounts/{account_id}/reset-password", path);
    setBusy(false);
    if (result.error || !result.data) return setError(problemText(result.error));
    setAsked(null);
    if ("temporary_password" in result.data) setIssued({ code: account.code, password: result.data.temporary_password });
    reload();
  }

  return (
    <>
      <PageHead
        title="Tài khoản"
        hint="Mỗi người dùng một tài khoản theo mã nhân viên. Tài khoản mới chưa thấy dự án nào cho tới khi được thêm vào."
        action={<Button onClick={() => setMaking(true)}><UserPlus aria-hidden className="size-4" />Tạo tài khoản</Button>}
      />
      <Alert message={loadError} />
      <Field id="tim-tai-khoan" label="Tìm theo mã hoặc tên" className="mb-4 max-w-sm">
        <Input id="tim-tai-khoan" type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
      </Field>
      {data === null ? <Skeleton className="h-40" /> : shown.length === 0 ? (
        <Empty icon={Users} title="Không có tài khoản nào khớp" />
      ) : (
        <AccountTable accounts={shown} onAsk={(change, account) => { setError(null); setAsked({ change, account }); }} />
      )}
      <NewAccount open={making} onClose={() => setMaking(false)} onMade={(made) => { setMaking(false); setIssued(made); reload(); }} />
      <TemporaryPassword issued={issued} onClose={() => setIssued(null)} />
      <Confirm
        open={asked !== null}
        title={asked ? TEXT[asked.change].title : ""}
        action={asked ? TEXT[asked.change].action : ""}
        danger={asked ? TEXT[asked.change].danger : false}
        busy={busy}
        error={error}
        onConfirm={() => void apply()}
        onClose={() => setAsked(null)}
      >
        <p className="font-medium">{asked?.account.name} ({asked?.account.code})</p>
        <p>{asked ? TEXT[asked.change].body : ""}</p>
      </Confirm>
    </>
  );
}
