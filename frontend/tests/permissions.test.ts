import { describe, expect, it } from "vitest";
import { can, daysLeft, reasonFor, reviewStep, tokenPage } from "../src/lib/permissions";

const approver = { permissions: ["project.view", "kb.propose", "kb.approve"] as const };
const dev = { permissions: ["project.view", "kb.propose"] as const };
const viewer = { permissions: ["project.view"] as const };

describe("can", () => {
  it("theo đúng quyền máy chủ trả về", () => {
    expect(can(dev, "kb.propose")).toBe(true);
    expect(can(dev, "kb.approve")).toBe(false);
  });
});

describe("reasonFor", () => {
  it("nói ai làm được", () => {
    expect(reasonFor("kb.approve")).toContain("BA, Tech lead hoặc Dev leader");
    expect(reasonFor("project.configure")).toContain("quản trị dự án");
  });
});

describe("reviewStep", () => {
  const base = { status: "warned", hasRepo: true, hasToken: true };
  it("trước khi có MR", () => {
    expect(reviewStep({ ...base, project: dev })).toBe("open");
    expect(reviewStep({ ...base, project: dev, hasRepo: false })).toBe("need-repo");
    expect(reviewStep({ ...base, project: dev, hasToken: false })).toBe("need-token");
    expect(reviewStep({ ...base, project: viewer })).toBe("wait-open");
    expect(reviewStep({ ...base, project: dev, status: "mr_opening" })).toBe("opening");
    expect(reviewStep({ ...base, project: dev, status: "needs_ba" })).toBe("not-ready");
    expect(reviewStep({ ...base, project: dev, status: "error" })).toBe("failed");
  });
  it("khi đã có MR", () => {
    const opened = { ...base, status: "mr_opened" };
    expect(reviewStep({ ...opened, project: approver })).toBe("merge");
    expect(reviewStep({ ...opened, project: approver, hasToken: false })).toBe("need-token");
    expect(reviewStep({ ...opened, project: dev })).toBe("wait-approval");
    expect(reviewStep({ ...opened, project: dev, hasToken: false })).toBe("wait-approval");
    expect(reviewStep({ ...opened, project: viewer, status: "merged" })).toBe("merged");
  });
});

describe("daysLeft", () => {
  it("đếm ngày còn lại của token", () => {
    const now = new Date("2027-01-01T10:00:00");
    expect(daysLeft("2027-01-11", now)).toBe(10);
    expect(daysLeft("2026-12-31", now)).toBe(-1);
    expect(daysLeft(null, now)).toBeNull();
  });
});

describe("tokenPage", () => {
  it("dẫn tới đúng trang tạo token", () => {
    expect(tokenPage({ kind: "gitlab", base_url: "https://git.cong-ty.test" })).toBe("https://git.cong-ty.test/-/user_settings/personal_access_tokens");
    expect(tokenPage({ kind: "github", base_url: "https://api.github.com" })).toBe("https://github.com/settings/personal-access-tokens");
    expect(tokenPage({ kind: "github", base_url: "https://ghe.test/api/v3" })).toBe("https://ghe.test/settings/personal-access-tokens");
  });
});
