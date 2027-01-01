import Link from "next/link";
import type { Project } from "@/lib/api";

export function NeedToken({ project, back }: { project: Project; back: string }) {
  return (
    <p className="text-sm">
      Bước này chạy bằng tài khoản Git của bạn. Bạn chưa nhập token cho {project.git_server_name}.{" "}
      <Link className="font-medium text-primary underline underline-offset-2" href={`/account?ve=${back}`}>Nhập token</Link>
    </p>
  );
}
