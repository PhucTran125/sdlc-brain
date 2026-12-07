"use client";

import { useCallback, useEffect } from "react";
import { api, type Compare, type Question, type Submission, unwrap } from "./api";
import { TERMINAL } from "./text";
import { usePolled } from "./usePolled";

type Snapshot = { submission: Submission; compare: Compare | null; questions: Question[] };

export function useSubmission(id: number) {
  const fetchAll = useCallback(async (): Promise<Snapshot> => {
    const path = { params: { path: { submission_id: id } } };
    const submission = await unwrap(api.GET("/api/submissions/{submission_id}", path));
    const compare =
      submission.round > 0 ? await unwrap(api.GET("/api/submissions/{submission_id}/compare", path)) : null;
    const questions = await unwrap(api.GET("/api/submissions/{submission_id}/questions", path));
    return { submission, compare, questions };
  }, [id]);
  const { data, error, reload } = usePolled(fetchAll, 4000);

  useEffect(() => {
    const source = new EventSource(`/api/submissions/${id}/events`);
    source.onmessage = (event: MessageEvent<string>) => {
      reload();
      const next = JSON.parse(event.data) as { status: string };
      if (TERMINAL.has(next.status)) source.close();
    };
    source.onerror = () => source.close();
    return () => source.close();
  }, [id, reload]);

  return {
    submission: data?.submission ?? null,
    compare: data?.compare ?? null,
    questions: data?.questions ?? [],
    error,
    reload,
  };
}
