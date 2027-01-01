"use client";

import clsx from "clsx";
import { Brain, FolderKanban, LogOut, ShieldCheck, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useMe } from "./AuthGate";
import { ThemeToggle } from "./ThemeToggle";

const LINKS = [
  { href: "/", label: "Dự án", icon: FolderKanban, admin: false, match: (p: string) => p === "/" || p.startsWith("/projects") || p.startsWith("/submissions") },
  { href: "/settings/accounts", label: "Quản trị", icon: ShieldCheck, admin: true, match: (p: string) => p.startsWith("/settings") },
];

const SQUARE = "inline-flex min-h-10 min-w-10 cursor-pointer items-center justify-center gap-2 rounded-lg border border-line bg-surface text-sm hover:bg-surface-2";

async function logout() {
  await fetch("/api/auth/logout", { method: "POST" });
  window.location.replace("/");
}

export function Nav() {
  const path = usePathname();
  const me = useMe();
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-surface/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-1 px-4 sm:gap-6 sm:px-6">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight max-[360px]:hidden">
          <span className="rounded-lg bg-primary p-1.5 text-primary-fg"><Brain aria-hidden className="size-5" /></span>
          <span className="sr-only sm:not-sr-only">SDLC Brain</span>
        </Link>
        <nav aria-label="Điều hướng chính" className="flex flex-1 gap-1">
          {LINKS.filter((link) => !link.admin || me?.is_admin).map(({ href, label, icon: Icon, match }) => (
            <Link
              key={href}
              href={href}
              aria-current={match(path) ? "page" : undefined}
              className={clsx(
                "flex min-h-10 items-center gap-2 whitespace-nowrap rounded-lg px-2 text-sm font-medium sm:px-3",
                match(path) ? "bg-info-bg text-info-fg" : "text-muted hover:bg-surface-2 hover:text-fg",
              )}
            >
              <Icon aria-hidden className="hidden size-4 shrink-0 sm:block" />
              {label}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <Link href="/account" aria-label={`Tài khoản của tôi${me ? `, ${me.name}` : ""}`} aria-current={path.startsWith("/account") ? "page" : undefined} className={clsx(SQUARE, "sm:px-3")}>
            <UserRound aria-hidden className="size-4 shrink-0" />
            <span className="hidden max-w-40 truncate sm:inline">{me?.name}</span>
          </Link>
          {me?.auth_mode === "password" ? (
            <button type="button" onClick={() => void logout()} aria-label="Đăng xuất" className={SQUARE}>
              <LogOut aria-hidden className="size-4" />
            </button>
          ) : null}
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
