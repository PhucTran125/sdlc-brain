"use client";

import clsx from "clsx";
import { CheckCircle2, Loader2, X, XCircle } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, problemText, type TestResult } from "@/lib/api";

type Phase = { kind: "idle" } | { kind: "connecting"; name: string } | { kind: "done"; name: string; result: TestResult } | { kind: "failed"; name: string; message: string };

type Connect = { connect: (name: string) => Promise<TestResult | null>; phase: Phase; dismiss: () => void };

const ConnectionContext = createContext<Connect | null>(null);

export function useConnection(): Connect {
  const value = useContext(ConnectionContext);
  if (!value) throw new Error("thiếu ConnectionProvider");
  return value;
}

const OK_VISIBLE_MS = 8000;

export function ConnectionProvider({ children }: { children: ReactNode }) {
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });

  const connect = useCallback(async (name: string) => {
    setPhase({ kind: "connecting", name });
    const { data, error } = await api.POST("/api/llm/profiles/{name}/test", { params: { path: { name } } });
    if (error || !data) {
      setPhase({ kind: "failed", name, message: problemText(error) });
      return null;
    }
    setPhase({ kind: "done", name, result: data });
    return data;
  }, []);

  const dismiss = useCallback(() => setPhase({ kind: "idle" }), []);

  useEffect(() => {
    if (phase.kind !== "done" || !phase.result.ok || phase.result.structured_ok === false) return;
    const timer = setTimeout(dismiss, OK_VISIBLE_MS);
    return () => clearTimeout(timer);
  }, [phase, dismiss]);

  const value = useMemo(() => ({ connect, phase, dismiss }), [connect, phase, dismiss]);
  return <ConnectionContext.Provider value={value}>{children}</ConnectionContext.Provider>;
}

function describe(phase: Phase): { tone: string; icon: ReactNode; text: string } | null {
  if (phase.kind === "connecting") {
    return {
      tone: "bg-info-bg text-info-fg",
      icon: <Loader2 aria-hidden className="size-4 animate-spin" />,
      text: `Đang kết nối tới agent “${phase.name}”...`,
    };
  }
  if (phase.kind === "failed") {
    return { tone: "bg-bad-bg text-bad-fg", icon: <XCircle aria-hidden className="size-4" />, text: `Kết nối “${phase.name}” thất bại: ${phase.message}` };
  }
  if (phase.kind === "done" && !phase.result.ok) {
    return { tone: "bg-bad-bg text-bad-fg", icon: <XCircle aria-hidden className="size-4" />, text: `Kết nối “${phase.name}” thất bại: ${phase.result.error ?? ""}` };
  }
  if (phase.kind === "done") {
    const weak = phase.result.structured_ok === false;
    return {
      tone: weak ? "bg-warn-bg text-warn-fg" : "bg-ok-bg text-ok-fg",
      icon: <CheckCircle2 aria-hidden className="size-4" />,
      text: weak
        ? `Đã kết nối “${phase.name}” (${phase.result.latency_ms} ms) nhưng đầu ra có cấu trúc chưa ổn. ${phase.result.error ?? ""}`
        : `Đã kết nối agent “${phase.name}” (${phase.result.latency_ms} ms, model ${phase.result.model}).`,
    };
  }
  return null;
}

export function ConnectionBar() {
  const { phase, dismiss } = useConnection();
  const view = describe(phase);
  if (!view) return null;
  return (
    <div
      role={phase.kind === "connecting" ? "status" : "alert"}
      aria-live={phase.kind === "connecting" ? "polite" : "assertive"}
      className={clsx("sticky top-16 z-10 border-b border-line", view.tone)}
    >
      <div className="mx-auto flex max-w-[1440px] items-center gap-3 px-4 py-2 text-sm font-medium sm:px-6">
        {view.icon}
        <span className="flex-1">{view.text}</span>
        {phase.kind === "connecting" ? null : (
          <button type="button" onClick={dismiss} aria-label="Đóng thông báo kết nối" className="cursor-pointer rounded p-1 hover:opacity-70">
            <X aria-hidden className="size-4" />
          </button>
        )}
      </div>
    </div>
  );
}
