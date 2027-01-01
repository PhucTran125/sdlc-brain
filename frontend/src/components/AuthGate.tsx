"use client";

import { Brain } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type Me, unwrap } from "@/lib/api";
import { onSessionProblem } from "@/lib/session";
import { LoginForm } from "./auth/LoginForm";
import { PasswordForm } from "./auth/PasswordForm";
import { Card } from "./ui/Card";
import { Alert, Spinner } from "./ui/Feedback";

type State =
  | { kind: "loading" }
  | { kind: "anon" }
  | { kind: "error"; message: string }
  | { kind: "user"; me: Me; expired: boolean };

const AuthContext = createContext<Me | null>(null);

export const useMe = () => useContext(AuthContext);

async function readMe(): Promise<State> {
  try {
    return { kind: "user", me: await unwrap(api.GET("/api/auth/me")), expired: false };
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return { kind: "anon" };
    return { kind: "error", message: e instanceof Error ? e.message : "Lỗi không rõ" };
  }
}

function Frame({ children }: { children: ReactNode }) {
  return (
    <main className="mx-auto max-w-md px-4 py-16 sm:py-24">
      <Card className="p-6">
        <span className="mb-4 inline-flex rounded-xl bg-primary p-3 text-primary-fg"><Brain aria-hidden className="size-7" /></span>
        {children}
      </Card>
    </main>
  );
}

export function AuthGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ kind: "loading" });
  const refresh = useCallback(() => { void readMe().then(setState); }, []);

  useEffect(() => {
    let alive = true;
    void readMe().then((next) => { if (alive) setState(next); });
    const stop = onSessionProblem((screen) => {
      if (screen === "password") return refresh();
      setState((now) => (now.kind === "user" ? { ...now, expired: true } : now));
    });
    return () => { alive = false; stop(); };
  }, [refresh]);

  if (state.kind === "loading") return <div className="p-8"><Spinner /></div>;
  if (state.kind === "error") return <div className="p-8"><Alert message={state.message} /></div>;
  if (state.kind === "anon") {
    return <Frame><LoginForm expired={false} onSignedIn={(me) => setState({ kind: "user", me, expired: false })} /></Frame>;
  }
  if (state.me.must_change_password) {
    return (
      <Frame>
        <h1 className="text-xl font-semibold">Đặt mật khẩu của bạn</h1>
        <p className="mb-4 mt-1 text-sm text-muted">Chào {state.me.name}. Mật khẩu tạm chỉ dùng để vào lần đầu, hãy đặt mật khẩu mới rồi dùng tiếp.</p>
        <PasswordForm code={state.me.code} currentLabel="Mật khẩu tạm" onChanged={refresh} />
      </Frame>
    );
  }
  const { me, expired } = state;
  function resume(next: Me) {
    if (next.code === me.code) setState({ kind: "user", me: next, expired: false });
    else window.location.reload();
  }
  return (
    <AuthContext.Provider value={me}>
      <div hidden={expired}>{children}</div>
      {expired ? <Frame><LoginForm expired onSignedIn={resume} /></Frame> : null}
    </AuthContext.Provider>
  );
}
