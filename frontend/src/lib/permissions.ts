import type { components } from "./schema";

export type Permission = components["schemas"]["Permission"];
export type Role = components["schemas"]["Role"];
type Holder = { permissions: readonly Permission[] };

export const can = (project: Holder, permission: Permission): boolean => project.permissions.includes(permission);

const APPROVERS = "BA, Tech lead hoặc Dev leader";

const WHO: Record<Permission, string> = {
  "project.view": "Chỉ thành viên dự án xem được.",
  "kb.propose": "Chỉ BA, Tester, Dev, Dev leader hoặc Tech lead đưa tài liệu và đề xuất được.",
  "kb.answer": `Chỉ ${APPROVERS} trả lời câu hỏi được.`,
  "kb.approve": `Chỉ ${APPROVERS} duyệt được.`,
  "members.view": "Chỉ Tech lead, Dev leader, PM và quản trị xem được danh sách thành viên.",
  "members.edit": "Chỉ quản trị dự án sửa được thành viên.",
  "project.configure": "Chỉ quản trị dự án sửa được cấu hình này.",
};

export const reasonFor = (permission: Permission): string => WHO[permission];

export type ReviewStep =
  | "not-ready" | "failed" | "need-repo" | "need-token" | "open" | "wait-open" | "opening" | "merge" | "wait-approval" | "merged";

type Review = { status: string; hasRepo: boolean; hasToken: boolean; project: Holder };

const FIXED: Record<string, ReviewStep> = { merged: "merged", mr_opening: "opening", error: "failed" };

function openedStep({ project, hasToken }: Review): ReviewStep {
  if (!can(project, "kb.approve")) return "wait-approval";
  return hasToken ? "merge" : "need-token";
}

function readyStep({ project, hasRepo, hasToken }: Review): ReviewStep {
  if (!can(project, "kb.propose")) return "wait-open";
  if (!hasRepo) return "need-repo";
  return hasToken ? "open" : "need-token";
}

export function reviewStep(review: Review): ReviewStep {
  const fixed = FIXED[review.status];
  if (fixed) return fixed;
  if (review.status === "mr_opened") return openedStep(review);
  return ["passed", "warned"].includes(review.status) ? readyStep(review) : "not-ready";
}

export function daysLeft(date: string | null, now = new Date()): number | null {
  if (!date) return null;
  const [year, month, day] = date.split("-").map(Number);
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((new Date(year ?? 0, (month ?? 1) - 1, day).getTime() - today.getTime()) / 86_400_000);
}

export function tokenPage(server: { kind: string; base_url: string }): string {
  const url = new URL(server.base_url);
  if (server.kind === "github") {
    const host = url.host === "api.github.com" ? "github.com" : url.host;
    return `${url.protocol}//${host}/settings/personal-access-tokens`;
  }
  return `${server.base_url}/-/user_settings/personal_access_tokens`;
}
