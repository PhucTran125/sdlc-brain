import clsx from "clsx";
import { AlertTriangle, CheckCircle2, Info, Loader2, XCircle } from "lucide-react";
import type { ReactNode } from "react";

type Kind = "error" | "warn" | "ok" | "info";

const KIND: Record<Kind, { box: string; icon: typeof Info }> = {
  error: { box: "border-bad-fg/30 bg-bad-bg text-bad-fg", icon: XCircle },
  warn: { box: "border-warn-fg/30 bg-warn-bg text-warn-fg", icon: AlertTriangle },
  ok: { box: "border-ok-fg/30 bg-ok-bg text-ok-fg", icon: CheckCircle2 },
  info: { box: "border-info-fg/30 bg-info-bg text-info-fg", icon: Info },
};

type NoticeProps = { kind?: Kind; children: ReactNode; className?: string; live?: boolean };

export function Notice({ kind = "info", children, className, live = false }: NoticeProps) {
  const { box, icon: Icon } = KIND[kind];
  return (
    <div role={kind === "error" ? "alert" : live ? "status" : undefined} className={clsx("my-3 flex gap-3 rounded-lg border p-3 text-sm", box, className)}>
      <Icon aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export function Alert({ message }: { message: string | null }) {
  return message ? <Notice kind="error">{message}</Notice> : null;
}

export function Spinner({ label = "Đang tải..." }: { label?: string }) {
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-muted">
      <Loader2 aria-hidden className="size-4 animate-spin" />
      {label}
    </p>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={clsx("animate-pulse rounded-lg bg-surface-2", className)} />;
}

type EmptyProps = { icon: typeof Info; title: string; children?: ReactNode };

export function Empty({ icon: Icon, title, children }: EmptyProps) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line px-6 py-10 text-center">
      <span className="rounded-full bg-surface-2 p-3 text-muted"><Icon aria-hidden className="size-6" /></span>
      <p className="font-medium">{title}</p>
      {children ? <div className="max-w-md text-sm text-muted">{children}</div> : null}
    </div>
  );
}
