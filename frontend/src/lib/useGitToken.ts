"use client";

import { api, type GitToken, type Project, unwrap } from "./api";
import { usePolled } from "./usePolled";

const fetchTokens = () => unwrap(api.GET("/api/me/git-tokens"));

export function useGitToken(project: Project): { token: GitToken | undefined; missing: boolean } {
  const { data } = usePolled<GitToken[]>(fetchTokens);
  const token = data?.find((t) => t.server_id === project.git_server_id);
  return { token, missing: project.git_server_id !== null && data !== null && token === undefined };
}
