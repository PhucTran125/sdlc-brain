import { describe, expect, it } from "vitest";
import { PRESETS, presetById } from "../src/lib/llmPresets";

describe("preset LLM", () => {
  it("preset local không gửi dữ liệu ra ngoài, preset cloud thì có", () => {
    expect(presetById("ollama")?.body.data_leaves_premises).toBe(false);
    expect(presetById("vllm")?.body.data_leaves_premises).toBe(false);
    expect(presetById("claude-sonnet")?.body.data_leaves_premises).toBe(true);
  });

  it("openai_compatible luôn có base_url, anthropic không bắt buộc", () => {
    for (const preset of PRESETS.filter((p) => p.body.adapter === "openai_compatible")) {
      expect(preset.body.base_url).toMatch(/^https?:\/\//);
    }
  });

  it("tên preset hợp lệ theo quy tắc của API", () => {
    for (const preset of PRESETS) expect(preset.name).toMatch(/^[a-z0-9][a-z0-9._-]{0,63}$/);
  });

  it("Claude Sonnet 5.5 không bật tham số lấy mẫu", () => {
    expect(presetById("claude-sonnet")?.body.sampling_params).toBe(false);
  });
});
