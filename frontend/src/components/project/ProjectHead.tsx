import { Users } from "lucide-react";
import Link from "next/link";
import type { Project } from "@/lib/api";
import { can } from "@/lib/permissions";
import { RenameProject } from "../ProjectName";
import { PageHead } from "../ui/Card";

export function ProjectHead({ project, onChanged }: { project: Project; onChanged: () => void }) {
  return (
    <PageHead
      eyebrow="Dự án"
      title={project.name}
      hint="Tải tài liệu thô lên, chọn file rồi chuẩn hóa thành mục tri thức có nguồn kiểm được."
      action={
        <div className="flex flex-wrap gap-3">
          {can(project, "project.configure") ? <RenameProject project={project} onSaved={onChanged} /> : null}
          <Link href={`/projects/${project.id}/members`} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-line bg-surface px-4 text-sm font-medium hover:bg-surface-2">
            <Users aria-hidden className="size-4" />
            Thành viên và quyền
          </Link>
        </div>
      }
    />
  );
}
