import createClient from "openapi-fetch";
import { reportSession } from "./session";
import type { components, paths } from "./schema";

export type Project = components["schemas"]["ProjectOut"];
export type RawItem = components["schemas"]["RawOut"];
export type Submission = components["schemas"]["SubmissionOut"];
export type Finding = components["schemas"]["FindingOut"];
export type Question = components["schemas"]["QuestionOut"];
export type Compare = components["schemas"]["CompareOut"];
export type Draft = components["schemas"]["DraftOut"];
export type Me = components["schemas"]["MeOut"];
export type Account = components["schemas"]["AccountOut"];
export type Member = components["schemas"]["MemberOut"];
export type Candidate = components["schemas"]["CandidateOut"];
export type RoleGuide = components["schemas"]["RoleGuideOut"];
export type GitServer = components["schemas"]["GitServerOut"];
export type GitToken = components["schemas"]["GitTokenOut"];

export const api = createClient<paths>({ baseUrl: "" });

async function watchSession(response: Response): Promise<void> {
  if (response.status !== 401 && response.status !== 403) return;
  const body = (await response.clone().json().catch(() => null)) as { code?: string } | null;
  reportSession(response.status, body?.code);
}

api.use({
  async onResponse({ response, schemaPath }) {
    if (schemaPath !== "/api/auth/login") await watchSession(response);
    return undefined;
  },
  onError() {
    return Response.json({ detail: "Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại." }, { status: 503 });
  },
});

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
  await watchSession(response);
  const body: unknown = await response.json();
  if (!response.ok) throw new ApiError(problemText(body), response.status);
  return body as RawItem[];
}
