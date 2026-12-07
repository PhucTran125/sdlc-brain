import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "SDLC Brain - Chuẩn hóa tài liệu",
  description: "Đẩy tài liệu thô, nhận lại mục tri thức đúng template, có nguồn kiểm được",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body>
        <a className="skip" href="#noi-dung">Bỏ qua tới nội dung chính</a>
        <header className="top">
          <Link className="brand" href="/">SDLC Brain</Link>
          <nav aria-label="Điều hướng chính"><Link href="/">Dự án</Link></nav>
        </header>
        <main id="noi-dung" tabIndex={-1}>{children}</main>
      </body>
    </html>
  );
}
