"use client";

import type { Account } from "@/lib/api";
import { dateText } from "@/lib/text";
import { Pill } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Table, Td, Th } from "../ui/Table";

export type Change = "lock" | "unlock" | "reset" | "make-admin" | "drop-admin";
type Props = { accounts: Account[]; onAsk: (change: Change, account: Account) => void };

function State({ account }: { account: Account }) {
  if (!account.is_active) return <Pill tone="bad">Đã khóa</Pill>;
  if (account.must_change_password) return <Pill tone="warn">Chờ đổi mật khẩu tạm</Pill>;
  return <Pill tone="ok">Đang hoạt động</Pill>;
}

export function AccountTable({ accounts, onAsk }: Props) {
  return (
    <Table caption="Danh sách tài khoản" className="min-w-[56rem]">
      <thead>
        <tr><Th>Mã nhân viên</Th><Th>Họ tên</Th><Th>Trạng thái</Th><Th>Đăng nhập gần nhất</Th><Th>Thao tác</Th></tr>
      </thead>
      <tbody>
        {accounts.map((account) => (
          <tr key={account.id}>
            <Td className="font-mono">{account.code}</Td>
            <Td className="font-medium">
              {account.name} {account.is_admin ? <Pill tone="info">Quản trị</Pill> : null}
            </Td>
            <Td><State account={account} /></Td>
            <Td className="whitespace-nowrap text-muted">{account.last_login_at ? dateText(account.last_login_at) : "Chưa lần nào"}</Td>
            <Td>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" aria-label={`Cấp lại mật khẩu cho ${account.code}`} onClick={() => onAsk("reset", account)}>Cấp lại mật khẩu</Button>
                <Button size="sm" variant="ghost" aria-label={`${account.is_admin ? "Bỏ quản trị của" : "Đặt làm quản trị"} ${account.code}`} onClick={() => onAsk(account.is_admin ? "drop-admin" : "make-admin", account)}>
                  {account.is_admin ? "Bỏ quản trị" : "Đặt làm quản trị"}
                </Button>
                <Button size="sm" variant={account.is_active ? "danger" : "secondary"} aria-label={`${account.is_active ? "Khóa" : "Mở khóa"} ${account.code}`} onClick={() => onAsk(account.is_active ? "lock" : "unlock", account)}>
                  {account.is_active ? "Khóa" : "Mở khóa"}
                </Button>
              </div>
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}
