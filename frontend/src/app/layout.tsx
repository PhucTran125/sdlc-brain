import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AuthGate } from "@/components/AuthGate";
import { ConnectionBar, ConnectionProvider } from "@/components/llm/Connection";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "SDLC Brain - Chuẩn hóa tài liệu",
  description: "Đẩy tài liệu thô, nhận lại mục tri thức đúng template, có nguồn kiểm được",
};

const THEME_SCRIPT = `try{var t=localStorage.getItem("theme");if(t==="dark"||(!t&&matchMedia("(prefers-color-scheme: dark)").matches))document.documentElement.classList.add("dark")}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-screen font-sans antialiased">
        <a
          href="#noi-dung"
          className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-fg"
        >
          Bỏ qua tới nội dung chính
        </a>
        <AuthGate>
          <ConnectionProvider>
            <Nav />
            <ConnectionBar />
            <main id="noi-dung" tabIndex={-1} className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6">
              {children}
            </main>
          </ConnectionProvider>
        </AuthGate>
      </body>
    </html>
  );
}
