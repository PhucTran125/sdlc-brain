import { STATUS_LABEL, VERDICT_LABEL } from "@/lib/text";
import { Pill, type Tone } from "./ui/Badge";

const TONE: Record<string, Tone> = {
  passed: "ok", warned: "warn", needs_ba: "warn", escalated: "bad", error: "bad",
  mr_opening: "info", mr_opened: "info", merged: "ok", processing: "info", queued: "neutral",
};

export function StatusBadge({ status }: { status: string }) {
  return <Pill tone={TONE[status] ?? "info"}>{STATUS_LABEL[status] ?? status}</Pill>;
}

export function VerdictBadge({ verdict }: { verdict: string | null | undefined }) {
  if (!verdict) return <span className="text-sm text-muted">Chưa có</span>;
  const tone: Tone = verdict === "PASS" ? "ok" : verdict === "PASS_WITH_WARNINGS" ? "warn" : "bad";
  return <Pill tone={tone}>{VERDICT_LABEL[verdict] ?? verdict}</Pill>;
}
