"use client";

import type { ReactNode } from "react";
import { Button } from "./Button";
import { Dialog } from "./Dialog";
import { Alert } from "./Feedback";

type Props = {
  open: boolean;
  title: string;
  action: string;
  danger?: boolean;
  busy: boolean;
  error: string | null;
  onConfirm: () => void;
  onClose: () => void;
  children: ReactNode;
};

export function Confirm({ open, title, action, danger = false, busy, error, onConfirm, onClose, children }: Props) {
  return (
    <Dialog open={open} title={title} onClose={onClose}>
      <div className="space-y-2 text-sm">{children}</div>
      <Alert message={error} />
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>Thôi</Button>
        <Button variant={danger ? "danger" : "primary"} disabled={busy} onClick={onConfirm}>{action}</Button>
      </div>
    </Dialog>
  );
}
