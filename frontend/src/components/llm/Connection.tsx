"use client";

import clsx from "clsx";
import { CheckCircle2, CircleSlash, Loader2, TriangleAlert, X, XCircle } from "lucide-react";
import Link from "next/link";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, problemText, type ConnectionStatus, type TestResult } from "@/lib/api";
import { describeStatus, type Tone, type View } from "@/lib/connectionView";

type Probe = { kind: "idle" } | { kind: "connecting"; name: string } | { kind: "failed"; name: string; message: string };

type Connect = {
  connect: (name: string) => Promise<TestResult | null>;
  refresh: () => void;
  probe: Probe;
};

const ConnectionContext = createContext<Connect | null>(null);

export function useConnection(): Connect {
  const value = useContext(ConnectionContext);
  if (!value) throw new Error("thiếu ConnectionProvider");
  return value;
}

const POLL_MS = 30_000;

type Shared = { status: ConnectionStatus | null; unreachable: boolean; weak: string | null };

const ShareContext = createContext<Shared>({ status: null, unreachable: false, weak: null });

export function ConnectionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<ConnectionStatus | null>(null);
  const [unreachable, setUnreachable] = useState(false);
  const [weak, setWeak] = useState<string | null>(null);
  const [probe, setProbe] = useState<Probe>({ kind: "idle" });
  const [tick, setTick] = useState(0);
  const refresh = useCallback(() => setTick((n) => n + 1), []);

  useEffect(() => {
    let alive = true;
    const run = async () => {
      const { data } = await api.GET("/api/llm/status").catch(() => ({ data: undefined }));
      if (!alive) return;
      if (data) setStatus(data);
      setUnreachable(!data);
    };
    const first = setTimeout(() => void run(), 0);
    const timer = setInterval(() => void run(), POLL_MS);
    const onVisible = () => document.visibilityState === "visible" && void run();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      alive = false;
      clearTimeout(first);
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [tick]);

  const connect = useCallback(
    async (name: string) => {
      setProbe({ kind: "connecting", name });
      const { data, error } = await api.POST("/api/llm/profiles/{name}/test", { params: { path: { name } } });
      if (error || !data) {
        setProbe({ kind: "failed", name, message: problemText(error) });
        return null;
      }
      setWeak(data.ok && data.structured_ok === false ? `${name}: ${data.error ?? "đầu ra có cấu trúc chưa ổn"}` : null);
      setProbe(data.ok ? { kind: "idle" } : { kind: "failed", name, message: data.error ?? "" });
      refresh();
      return data;
    },
    [refresh],
  );

  const value = useMemo(() => ({ connect, refresh, probe }), [connect, refresh, probe]);
  const shared = useMemo(() => ({ status, unreachable, weak }), [status, unreachable, weak]);
  return (
    <ConnectionContext.Provider value={value}>
      <ShareContext.Provider value={shared}>{children}</ShareContext.Provider>
    </ConnectionContext.Provider>
  );
}

const TONES: Record<Tone, string> = {
  info: "bg-info-bg text-info-fg",
  ok: "bg-ok-bg text-ok-fg",
  warn: "bg-warn-bg text-warn-fg",
  bad: "bg-bad-bg text-bad-fg",
};

function Icon({ tone, busy }: { tone: Tone; busy: boolean }) {
  if (busy) return <Loader2 aria-hidden className="size-4 shrink-0 animate-spin" />;
  if (tone === "ok") return <CheckCircle2 aria-hidden className="size-4 shrink-0" />;
  if (tone === "bad") return <XCircle aria-hidden className="size-4 shrink-0" />;
  return tone === "warn" ? <TriangleAlert aria-hidden className="size-4 shrink-0" /> : <CircleSlash aria-hidden className="size-4 shrink-0" />;
}

export function ConnectionBar() {
  const { probe } = useConnection();
  const { status, unreachable, weak } = useContext(ShareContext);
  const [hiddenFailure, setHiddenFailure] = useState<string | null>(null);
  const failureKey = probe.kind === "failed" ? `${probe.name}:${probe.message}` : null;
  const shown = failureKey !== null && failureKey === hiddenFailure ? { kind: "idle" as const } : probe;
  const view: View | null = describeStatus({ probe: shown, status, unreachable, weak });
  if (!view) return null;
  const urgent = view.tone === "bad";
  return (
    <div
      role={urgent ? "alert" : "status"}
      aria-live={urgent ? "assertive" : "polite"}
      data-state={view.state}
      className={clsx("sticky top-16 z-10 border-b border-line", TONES[view.tone])}
    >
      <div className="mx-auto flex max-w-[1440px] items-center gap-3 px-4 py-2 text-sm font-medium sm:px-6">
        <Icon tone={view.tone} busy={view.state === "connecting"} />
        <span className="flex-1">
          {view.text}
          {view.link ? (
            <>
              {" "}
              <Link href="/settings/llm" className="underline underline-offset-2">Cài đặt AI</Link>
            </>
          ) : null}
        </span>
        {view.transient ? (
          <button type="button" onClick={() => setHiddenFailure(failureKey)} aria-label="Đóng thông báo kết nối" className="cursor-pointer rounded p-1 hover:opacity-70">
            <X aria-hidden className="size-4" />
          </button>
        ) : null}
      </div>
    </div>
  );
}
