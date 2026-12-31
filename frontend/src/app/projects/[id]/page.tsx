"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect } from "react";
import { GitSettings } from "@/components/GitSettings";
import { NotFound } from "@/components/NotFound";
import { BatchesCard } from "@/components/project/BatchesCard";
import { FilesCard } from "@/components/project/FilesCard";
import { ProjectHead } from "@/components/project/ProjectHead";
import { Alert, Skeleton } from "@/components/ui/Feedback";
import { api, unwrap } from "@/lib/api";
import { usePolled } from "@/lib/usePolled";

export default function ProjectPage() {
  const projectId = Number(useParams<{ id: string }>().id);
  const fetchAll = useCallback(async () => {
    const path = { params: { path: { project_id: projectId } } };
    const [project, raws, subs] = await Promise.all([
      unwrap(api.GET("/api/projects/{project_id}", path)),
      unwrap(api.GET("/api/projects/{project_id}/raws", path)),
      unwrap(api.GET("/api/projects/{project_id}/submissions", path)),
    ]);
    return { project, raws, subs };
  }, [projectId]);
  const { data, error, reload } = usePolled(fetchAll, 5000);
  const name = data?.project.name;

  useEffect(() => {
    document.title = name ? `${name} - SDLC Brain` : "SDLC Brain";
  }, [name]);

  if (data === null) return error ? <NotFound what="dự án" /> : <Skeleton className="h-60" />;
  return (
    <div className="space-y-6">
      <ProjectHead project={data.project} onChanged={reload} />
      <Alert message={error} />
      <FilesCard project={data.project} raws={data.raws} onChanged={reload} />
      <BatchesCard subs={data.subs} />
      <div id="kho-git" className="scroll-mt-32">
        <GitSettings key={data.project.id} project={data.project} onSaved={reload} />
      </div>
    </div>
  );
}
