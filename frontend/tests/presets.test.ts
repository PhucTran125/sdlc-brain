import { describe, expect, it } from "vitest";
import { guessSource, hostForContainer, SOURCES, sourceById, suggestName } from "../src/lib/llmPresets";
import type { LlmProfile } from "../src/lib/api";

const profile = (patch: Partial<LlmProfile>) => ({ adapter: "openai_compatible", base_url: null, ...patch }) as LlmProfile;

describe("nguồn LLM", () => {
  it("nguồn chạy trên máy không gửi dữ liệu ra ngoài, nguồn trả phí thì có", () => {
    for (const s of SOURCES.filter((x) => x.tag === "Chạy trên máy")) expect(s.body.data_leaves_premises).toBe(false);
    for (const s of SOURCES.filter((x) => x.tag === "Trả phí")) expect(s.body.data_leaves_premises).toBe(true);
  });

  it("nguồn kiểu OpenAI luôn có địa chỉ máy chủ, nguồn trả phí cần khóa", () => {
    for (const s of SOURCES.filter((x) => x.body.adapter === "openai_compatible")) {
      expect(s.body.base_url).toMatch(/^https?:\/\//);
    }
    expect(sourceById("claude").needsKey).toBe(true);
    expect(sourceById("ollama").needsKey).toBe(false);
  });

  it("Claude Sonnet 5.5 không bật tham số lấy mẫu", () => {
    expect(sourceById("claude").body.sampling_params).toBe(false);
  });

  it("đoán nguồn từ profile đã lưu", () => {
    expect(guessSource(profile({ adapter: "anthropic" }))).toBe("claude");
    expect(guessSource(profile({ base_url: "http://localhost:11434/v1" }))).toBe("ollama");
    expect(guessSource(profile({ base_url: "http://x:1234/v1" }))).toBe("lmstudio");
    expect(guessSource(profile({ base_url: "https://api.openai.com/v1" }))).toBe("openai");
    expect(guessSource(profile({ base_url: "http://gw.local/v1" }))).toBe("other");
  });

  it("trong Docker đổi localhost thành host.docker.internal", () => {
    expect(hostForContainer("http://localhost:11434/v1", true)).toBe("http://host.docker.internal:11434/v1");
    expect(hostForContainer("http://localhost:11434/v1", false)).toBe("http://localhost:11434/v1");
    expect(hostForContainer("https://api.openai.com/v1", true)).toBe("https://api.openai.com/v1");
  });

  it("tên profile tự sinh hợp lệ theo quy tắc của API", () => {
    expect(suggestName("ollama", "Qwen3:14B")).toMatch(/^[a-z0-9][a-z0-9._-]{0,63}$/);
    expect(suggestName("claude", "")).toBe("claude-model");
    expect(suggestName("other", "x".repeat(200)).length).toBeLessThanOrEqual(64);
  });
});
