"use client";

import { Brain, LogIn } from "lucide-react";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, unwrap } from "@/lib/api";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { Alert, Spinner } from "./ui/Feedback";

type Me = { user: string; is_admin: boolean; auth_mode: string };
type State = { kind: "loading" } | { kind: "anon" } | { kind: "error"; message: string } | { kind: "user"; me: Me };

const AuthContext = createContext<Me | null>(null);

export const useMe = () => useContext(AuthContext);

function Login() {
  return (
    <div className="mx-auto mt-24 max-w-md">
      <Card className="text-center">
        <span className="mx-auto mb-4 inline-flex rounded-xl bg-primary p-3 text-primary-fg"><Brain aria-hidden className="size-7" /></span>
        <h1 className="text-xl font-semibold">Đăng nhập SDLC Brain</h1>
        <p className="mt-2 text-sm text-muted">Dùng tài khoản GitHub đã được quản trị viên cấp quyền.</p>
        <a href="/api/auth/login" className="mt-5 inline-block">
          <Button className="w-full" tabIndex={-1}>
            <LogIn aria-hidden className="size-4" />
            Đăng nhập với GitHub
          </Button>
        </a>
      </Card>
    </div>
  );
}

export function AuthGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let alive = true;
    unwrap(api.GET("/api/auth/me"))
      .then((me) => alive && setState({ kind: "user", me }))
      .catch((e: unknown) => {
        if (!alive) return;
        const anon = e instanceof ApiError && e.status === 401;
        setState(anon ? { kind: "anon" } : { kind: "error", message: e instanceof Error ? e.message : "Lỗi không rõ" });
      });
    return () => { alive = false; };
  }, []);

  if (state.kind === "user") return <AuthContext.Provider value={state.me}>{children}</AuthContext.Provider>;
  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6">
      {state.kind === "loading" ? <Spinner /> : null}
      {state.kind === "error" ? <Alert message={state.message} /> : null}
      {state.kind === "anon" ? <Login /> : null}
    </div>
  );
}
