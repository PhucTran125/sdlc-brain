import type { ConnectionStatus } from "./api";

export type Tone = "info" | "ok" | "warn" | "bad";

export type View = {
  state: "connecting" | "test_failed" | "unreachable" | "demo" | "none" | "failed" | "weak" | "connected";
  tone: Tone;
  text: string;
  link?: boolean;
  transient?: boolean;
};

type Probe = { kind: "idle" } | { kind: "connecting"; name: string } | { kind: "failed"; name: string; message: string };

type Input = { probe: Probe; status: ConnectionStatus | null; unreachable: boolean; weak: string | null };

const labelOf = (a: { profile: string; model: string }) => `${a.profile} (${a.model})`;

export function describeStatus({ probe, status, unreachable, weak }: Input): View | null {
  if (probe.kind === "connecting") {
    return { state: "connecting", tone: "info", text: `Đang kết nối tới agent “${probe.name}”...` };
  }
  if (probe.kind === "failed") {
    return { state: "test_failed", tone: "bad", text: `Kết nối “${probe.name}” thất bại: ${probe.message}`, transient: true };
  }
  if (unreachable) {
    return { state: "unreachable", tone: "bad", text: "Mất kết nối tới máy chủ, đang thử lại." };
  }
  if (!status) return null;
  if (status.demo_mode) {
    return { state: "demo", tone: "warn", text: "Chế độ demo: chưa dùng AI thật.", link: true };
  }
  if (status.agents.length === 0) {
    return { state: "none", tone: "warn", text: "Chưa có agent nào được gán vai trò extractor hoặc guard.", link: true };
  }
  const down = status.agents.filter((a) => a.state === "failed");
  if (down.length > 0) {
    const detail = down.map((a) => `${labelOf(a)}: ${a.error ?? "không rõ lỗi"}`).join("; ");
    return { state: "failed", tone: "bad", text: `Mất kết nối agent ${detail}`, link: true };
  }
  const names = status.agents.map((a) => `${labelOf(a)} [${a.roles.join(", ")}]`).join("; ");
  if (weak) {
    return { state: "weak", tone: "warn", text: `Đã kết nối: ${names}. Cảnh báo đầu ra có cấu trúc: ${weak}` };
  }
  return { state: "connected", tone: "ok", text: `Đã kết nối: ${names}` };
}
