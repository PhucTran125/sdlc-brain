import type { LlmProfile, ProfileBody } from "./api";

export type Preset = { id: string; label: string; hint: string; name: string; body: ProfileBody };

const BASE: ProfileBody = {
  adapter: "openai_compatible",
  model: "",
  base_url: null,
  api_key: null,
  clear_key: false,
  api_key_env: null,
  data_leaves_premises: true,
  refusal_fallback: false,
  structured_output: "none",
  prompt_cache: "none",
  context_tokens: 32768,
  vision: false,
  sampling_params: false,
  max_concurrency: 2,
  timeout_s: 300,
  input_per_mtok: 0,
  output_per_mtok: 0,
  cache_read_per_mtok: 0,
  cache_write_per_mtok: 0,
};

export const PRESETS: Preset[] = [
  {
    id: "claude-sonnet",
    label: "Claude Sonnet 5.5",
    hint: "Anthropic, nhanh, hợp vai trò trích xuất",
    name: "claude-sonnet",
    body: {
      ...BASE,
      adapter: "anthropic",
      model: "claude-sonnet-5-5",
      refusal_fallback: true,
      structured_output: "native_schema",
      prompt_cache: "explicit",
      context_tokens: 1_000_000,
      vision: true,
      max_concurrency: 4,
      timeout_s: 600,
      input_per_mtok: 2,
      output_per_mtok: 10,
      cache_read_per_mtok: 0.1,
      cache_write_per_mtok: 2.5,
    },
  },
  {
    id: "claude-opus",
    label: "Claude Opus 5.5",
    hint: "Anthropic, mạnh hơn, hợp vai trò guard",
    name: "claude-opus",
    body: {
      ...BASE,
      adapter: "anthropic",
      model: "claude-opus-5-5",
      refusal_fallback: true,
      structured_output: "native_schema",
      prompt_cache: "explicit",
      context_tokens: 1_000_000,
      vision: true,
      timeout_s: 900,
      input_per_mtok: 4,
      output_per_mtok: 20,
      cache_read_per_mtok: 0.2,
      cache_write_per_mtok: 5,
    },
  },
  {
    id: "ollama",
    label: "Ollama (chạy trên máy)",
    hint: "Dữ liệu không rời máy. Trong Docker dùng host.docker.internal thay localhost",
    name: "ollama",
    body: {
      ...BASE,
      model: "qwen3:14b",
      base_url: "http://localhost:11434/v1",
      data_leaves_premises: false,
      structured_output: "native_schema",
      sampling_params: true,
      max_concurrency: 1,
      timeout_s: 900,
    },
  },
  {
    id: "vllm",
    label: "vLLM / máy chủ nội bộ",
    hint: "Endpoint kiểu OpenAI chạy trong hạ tầng của bạn",
    name: "local-vllm",
    body: {
      ...BASE,
      model: "local-model",
      base_url: "http://localhost:8000/v1",
      data_leaves_premises: false,
      structured_output: "native_schema",
      prompt_cache: "automatic_prefix",
      sampling_params: true,
    },
  },
  {
    id: "openai",
    label: "Dịch vụ tương thích OpenAI",
    hint: "OpenAI, OpenRouter, gateway của công ty... dữ liệu rời máy",
    name: "openai",
    body: {
      ...BASE,
      model: "",
      base_url: "https://api.openai.com/v1",
      structured_output: "json_mode",
      sampling_params: true,
      context_tokens: 128_000,
    },
  },
];

function firstPreset(): Preset {
  const first = PRESETS[0];
  if (!first) throw new Error("thiếu preset LLM");
  return first;
}

export const DEFAULT_PRESET = firstPreset();

export function presetById(id: string): Preset | undefined {
  return PRESETS.find((p) => p.id === id);
}

export const STRUCTURED_LABEL: Record<string, string> = {
  native_schema: "JSON schema gốc",
  json_mode: "JSON mode",
  none: "Không hỗ trợ (nhắc trong prompt)",
};

export const CACHE_LABEL: Record<string, string> = {
  explicit: "Tường minh (Anthropic)",
  automatic_prefix: "Tự động theo tiền tố",
  none: "Không",
};

export function bodyFromProfile(profile: LlmProfile): ProfileBody {
  const values = profile as unknown as Record<string, unknown>;
  const kept = Object.entries(BASE).map(([key, fallback]) => [key, values[key] ?? fallback]);
  return { ...Object.fromEntries(kept), api_key: null, clear_key: false } as ProfileBody;
}
