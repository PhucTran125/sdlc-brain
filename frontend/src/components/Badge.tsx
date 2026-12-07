import { STATUS_LABEL, VERDICT_LABEL } from "@/lib/text";

const TONE: Record<string, string> = {
  passed: "ok", warned: "warn", needs_ba: "warn", escalated: "bad", error: "bad",
  mr_opened: "info", merged: "ok", processing: "info", queued: "info",
};

export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge ${TONE[status] ?? "info"}`}>{STATUS_LABEL[status] ?? status}</span>;
}

export function VerdictBadge({ verdict }: { verdict: string | null | undefined }) {
  if (!verdict) return <span className="muted">chưa có</span>;
  const tone = verdict === "PASS" ? "ok" : verdict === "PASS_WITH_WARNINGS" ? "warn" : "bad";
  return <span className={`badge ${tone}`}>{VERDICT_LABEL[verdict] ?? verdict}</span>;
}

export function Alert({ message }: { message: string | null }) {
  return message ? <p role="alert" className="alert">{message}</p> : null;
}
