"use client";

import clsx from "clsx";
import { Brain, FolderKanban, LogOut, Settings2 } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useMe } from "./AuthGate";
import { Pill } from "./ui/Badge";
import { ThemeToggle } from "./ThemeToggle";

const LINKS = [
  { href: "/", label: "Dự án", icon: FolderKanban, match: (p: string) => p === "/" || p.startsWith("/projects") || p.startsWith("/submissions") },
  { href: "/settings/llm", label: "Cài đặt AI", icon: Settings2, match: (p: string) => p.startsWith("/settings") },
];

async function logout() {
  await fetch("/api/auth/logout", { method: "POST" });
  window.location.reload();
}

export function Nav() {
  const path = usePathname();
  const me = useMe();
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-surface/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-6 px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="rounded-lg bg-primary p-1.5 text-primary-fg"><Brain aria-hidden className="size-5" /></span>
          SDLC Brain
        </Link>
        <nav aria-label="Điều hướng chính" className="flex flex-1 gap-1">
          {LINKS.map(({ href, label, icon: Icon, match }) => (
            <Link
              key={href}
              href={href}
              aria-current={match(path) ? "page" : undefined}
              className={clsx(
                "flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium",
                match(path) ? "bg-info-bg text-info-fg" : "text-muted hover:bg-surface-2 hover:text-fg",
              )}
            >
              <Icon aria-hidden className="size-4" />
              {label}
            </Link>
          ))}
        </nav>
        {me && me.auth_mode === "oauth" ? (
          <div className="flex items-center gap-2 text-sm">
            <span className="hidden sm:inline">{me.user}</span>
            {me.is_admin ? <Pill tone="info">Quản trị</Pill> : null}
            <button
              type="button"
              onClick={() => void logout()}
              aria-label="Đăng xuất"
              className="inline-flex size-10 cursor-pointer items-center justify-center rounded-lg border border-line bg-surface hover:bg-surface-2"
            >
              <LogOut aria-hidden className="size-4" />
            </button>
          </div>
        ) : null}
        <ThemeToggle />
      </div>
    </header>
  );
}
