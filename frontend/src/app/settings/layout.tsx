"use client";

import clsx from "clsx";
import { ShieldX } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useMe } from "@/components/AuthGate";
import { Empty } from "@/components/ui/Feedback";

const TABS = [
  { href: "/settings/accounts", label: "Tài khoản" },
  { href: "/settings/git-servers", label: "Máy chủ Git" },
];

export default function SettingsLayout({ children }: { children: ReactNode }) {
  const me = useMe();
  const path = usePathname();
  if (!me?.is_admin) {
    return (
      <>
        <h1 className="sr-only">Quản trị</h1>
        <Empty icon={ShieldX} title="Bạn không có quyền vào trang này">Chỉ quản trị hệ thống dùng được trang Quản trị.</Empty>
      </>
    );
  }
  return (
    <>
      <nav aria-label="Mục quản trị" className="mb-6 flex gap-1 border-b border-line">
        {TABS.map((tab) => (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={path === tab.href ? "page" : undefined}
            className={clsx("-mb-px inline-flex min-h-10 items-center border-b-2 px-4 text-sm font-medium", path === tab.href ? "border-primary text-primary" : "border-transparent text-muted hover:text-fg")}
          >
            {tab.label}
          </Link>
        ))}
      </nav>
      {children}
    </>
  );
}
