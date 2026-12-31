"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { Notice } from "../ui/Feedback";

export type Issued = { code: string; password: string };

export function TemporaryPassword({ issued, onClose }: { issued: Issued | null; onClose: () => void }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    if (!issued) return;
    await navigator.clipboard.writeText(issued.password).then(() => setCopied(true), () => setCopied(false));
  }

  function close() {
    setCopied(false);
    onClose();
  }

  return (
    <Dialog open={issued !== null} title={`Mật khẩu tạm của ${issued?.code ?? ""}`} onClose={close}>
      <p className="text-sm">Đưa mật khẩu này cho đúng người. Dùng được 7 ngày và phải đổi ở lần đăng nhập đầu.</p>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <code data-testid="mat-khau-tam" className="select-all rounded-lg border border-line bg-surface-2 px-4 py-2 font-mono text-lg tracking-wide">{issued?.password}</code>
        <Button variant="secondary" onClick={() => void copy()}>
          {copied ? <Check aria-hidden className="size-4" /> : <Copy aria-hidden className="size-4" />}
          {copied ? "Đã sao chép" : "Sao chép"}
        </Button>
      </div>
      <Notice kind="warn">Đóng cửa sổ này là không xem lại được. Lỡ mất thì cấp lại mật khẩu khác.</Notice>
      <div className="flex justify-end"><Button onClick={close}>Tôi đã lưu lại</Button></div>
    </Dialog>
  );
}
