import { describe, expect, it } from "vitest";
import { describeStatus } from "../src/lib/connectionView";
import type { ConnectionStatus } from "../src/lib/api";

const idle = { kind: "idle" } as const;
const agent = (patch: Partial<ConnectionStatus["agents"][number]> = {}) => ({
  profile: "claude",
  model: "claude-sonnet-5-5",
  roles: ["extractor", "guard_llm"],
  state: "connected" as const,
  error: null,
  latency_ms: 40,
  ...patch,
});
const status = (agents: ConnectionStatus["agents"], demo = false): ConnectionStatus => ({ demo_mode: demo, agents });
const base = { probe: idle, unreachable: false, weak: null };

describe("thanh trạng thái kết nối", () => {
  it("chưa có dữ liệu thì chưa hiện gì", () => {
    expect(describeStatus({ ...base, status: null })).toBeNull();
  });

  it("agent đang kết nối thì xanh và nêu model, vai trò", () => {
    const view = describeStatus({ ...base, status: status([agent()]) });
    expect(view).toMatchObject({ state: "connected", tone: "ok" });
    expect(view?.text).toContain("claude-sonnet-5-5");
    expect(view?.text).toContain("extractor, guard_llm");
    expect(view?.transient).toBeFalsy();
  });

  it("mất kết nối thì đỏ và kèm lỗi", () => {
    const view = describeStatus({ ...base, status: status([agent({ state: "failed", error: "HTTP 401" })]) });
    expect(view).toMatchObject({ state: "failed", tone: "bad" });
    expect(view?.text).toContain("HTTP 401");
  });

  it("không tới được máy chủ thì đỏ, ưu tiên hơn trạng thái cũ", () => {
    expect(describeStatus({ ...base, unreachable: true, status: status([agent()]) })).toMatchObject({ state: "unreachable", tone: "bad" });
  });

  it("demo và chưa gán vai trò thì vàng, có đường dẫn tới cài đặt", () => {
    expect(describeStatus({ ...base, status: status([], true) })).toMatchObject({ state: "demo", tone: "warn", link: true });
    expect(describeStatus({ ...base, status: status([]) })).toMatchObject({ state: "none", tone: "warn", link: true });
  });

  it("đang thử kết nối ghi đè mọi trạng thái, thử thất bại đóng được", () => {
    const connecting = describeStatus({ ...base, probe: { kind: "connecting", name: "x" }, status: status([agent()]) });
    expect(connecting).toMatchObject({ state: "connecting", tone: "info" });
    const failed = describeStatus({ ...base, probe: { kind: "failed", name: "x", message: "từ chối" }, status: status([agent()]) });
    expect(failed).toMatchObject({ state: "test_failed", tone: "bad", transient: true });
  });

  it("đầu ra có cấu trúc chưa ổn thì cảnh báo vàng nhưng vẫn là đã kết nối", () => {
    const view = describeStatus({ ...base, weak: "ollama: không ra JSON", status: status([agent()]) });
    expect(view).toMatchObject({ state: "weak", tone: "warn" });
    expect(view?.text).toContain("Đã kết nối");
  });
});
