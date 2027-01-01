"use client";

import { Users } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState } from "react";
import { AddMember } from "@/components/members/AddMember";
import { MemberTable } from "@/components/members/MemberTable";
import { RoleGuide } from "@/components/members/RoleGuide";
import { NotFound } from "@/components/NotFound";
import { PageHead } from "@/components/ui/Card";
import { Alert, Empty, Skeleton } from "@/components/ui/Feedback";
import { Tabs } from "@/components/ui/Tabs";
import { api, unwrap } from "@/lib/api";
import { can, reasonFor } from "@/lib/permissions";
import { usePolled } from "@/lib/usePolled";

type TabKey = "nguoi" | "quyen";

export default function MembersPage() {
  const projectId = Number(useParams<{ id: string }>().id);
  const [tab, setTab] = useState<TabKey>("nguoi");
  const fetchAll = useCallback(async () => {
    const path = { params: { path: { project_id: projectId } } };
    const [project, guide] = await Promise.all([unwrap(api.GET("/api/projects/{project_id}", path)), unwrap(api.GET("/api/roles"))]);
    const members = can(project, "members.view") ? await unwrap(api.GET("/api/projects/{project_id}/members", path)) : null;
    return { project, guide, members };
  }, [projectId]);
  const { data, error, reload } = usePolled(fetchAll);

  if (data === null) return error ? <NotFound what="dự án" /> : <Skeleton className="h-60" />;
  const { project, guide, members } = data;
  const canEdit = can(project, "members.edit");
  return (
    <>
      <PageHead
        title="Thành viên"
        eyebrow={<Link className="text-primary underline underline-offset-2" href={`/projects/${project.id}`}>{project.name}</Link>}
        hint="Vai trò quyết định mỗi người thấy và làm được gì trong dự án này."
      />
      <Alert message={error} />
      <Tabs label="Phần" value={tab} onChange={setTab} tabs={[{ key: "nguoi", label: "Người trong dự án" }, { key: "quyen", label: "Quyền của vai trò" }]} />
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="space-y-6">
        {tab === "quyen" ? <RoleGuide guide={guide} /> : members === null ? (
          <Empty icon={Users} title="Bạn không xem được danh sách này">{reasonFor("members.view")}</Empty>
        ) : (
          <>
            {canEdit ? <AddMember projectId={project.id} guide={guide} members={members.map((m) => m.account_id)} onAdded={reload} /> : null}
            {members.length === 0 ? <Empty icon={Users} title="Dự án chưa có thành viên">Thêm ít nhất một BA và một quản trị dự án để bắt đầu.</Empty> : (
              <MemberTable projectId={project.id} guide={guide} members={members} canEdit={canEdit} onChanged={reload} />
            )}
          </>
        )}
      </div>
    </>
  );
}
