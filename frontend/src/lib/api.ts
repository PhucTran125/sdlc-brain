import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Project = components["schemas"]["ProjectOut"];
export type RawItem = components["schemas"]["RawOut"];
export type Submission = components["schemas"]["SubmissionOut"];
export type Finding = components["schemas"]["FindingOut"];
export type Question = components["schemas"]["QuestionOut"];
export type Compare = components["schemas"]["CompareOut"];
export type Draft = components["schemas"]["DraftOut"];
export type LlmSettings = components["schemas"]["LlmSettingsOut"];
export type LlmProfile = components["schemas"]["ProfileOut"];
export type ProfileBody = components["schemas"]["ProfileIn"];
export type TestResult = components["schemas"]["TestOut"];
export type AgentStatus = components["schemas"]["AgentStatusOut"];
export type ConnectionStatus = components["schemas"]["StatusOut"];
export type Qualification = components["schemas"]["QualificationOut"];

export const api = createClient<paths>({ baseUrl: "" });

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Problem = { detail?: string; title?: string };

export function problemText(error: unknown): string {
  const problem = error as Problem | undefined;
  return problem?.detail ?? problem?.title ?? "Có lỗi xảy ra, thử lại sau";
}

export async function unwrap<T>(
  result: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await result;
  if (data === undefined) throw new ApiError(problemText(error), response.status);
  return data;
}

export async function uploadFiles(projectId: number, files: File[]): Promise<RawItem[]> {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  const response = await fetch(`/api/projects/${projectId}/raws`, { method: "POST", body: form });
  const body: unknown = await response.json();
  if (!response.ok) throw new ApiError(problemText(body), response.status);
  return body as RawItem[];
}
