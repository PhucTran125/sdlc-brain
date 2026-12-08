import type { LlmProfile, ProfileBody } from "./api";

export type SourceId = "claude" | "openai" | "ollama" | "lmstudio" | "other";

export type Source = {
  id: SourceId;
  label: string;
  tag: "Trả phí" | "Chạy trên máy";
  hint: string;
  needsKey: boolean;
  models: string[];
  modelHint: string;
  steps: string[];
  body: ProfileBody;
};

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

const LOCAL: ProfileBody = {
  ...BASE,
  data_leaves_premises: false,
  structured_output: "native_schema",
  sampling_params: true,
  max_concurrency: 1,
  timeout_s: 900,
};

export const SOURCES: Source[] = [
  {
    id: "claude",
    label: "Claude (Anthropic)",
    tag: "Trả phí",
    hint: "Khóa API từ console.anthropic.com",
    needsKey: true,
    models: ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"],
    modelHint: "Sonnet hợp vai trò trích xuất, Opus hợp vai trò guard.",
    steps: ["Tạo khóa API ở console.anthropic.com, dán vào ô Khóa API."],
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
    id: "openai",
    label: "OpenAI / Codex",
    tag: "Trả phí",
    hint: "Khóa API từ platform.openai.com",
    needsKey: true,
    models: [],
    modelHint: "Nhập đúng tên model chat có trong tài khoản OpenAI của bạn. Model chỉ có Responses API chưa được hỗ trợ.",
    steps: ["Tạo khóa API ở platform.openai.com, dán vào ô Khóa API."],
    body: {
      ...BASE,
      base_url: "https://api.openai.com/v1",
      structured_output: "json_mode",
      sampling_params: true,
      context_tokens: 128_000,
    },
  },
  {
    id: "ollama",
    label: "Ollama",
    tag: "Chạy trên máy",
    hint: "Miễn phí, dữ liệu không rời máy",
    needsKey: false,
    models: ["qwen3:14b", "llama3.1:8b", "gemma3:12b"],
    modelHint: "Tên model đúng như khi chạy `ollama list`.",
    steps: [
      "Cài Ollama (ollama.com) và mở lên; lệnh `ollama serve` nếu dùng dòng lệnh.",
      "Tải model: `ollama pull qwen3:14b` (hoặc model khác), rồi nhập đúng tên model vào ô bên dưới.",
      "Không cần khóa API. Bấm Lưu và kết nối để thử.",
    ],
    body: { ...LOCAL, model: "qwen3:14b", base_url: "http://localhost:11434/v1" },
  },
  {
    id: "lmstudio",
    label: "LM Studio",
    tag: "Chạy trên máy",
    hint: "Miễn phí, giao diện đồ họa",
    needsKey: false,
    models: [],
    modelHint: "Tên model hiện trong LM Studio, mục Developer.",
    steps: [
      "Trong LM Studio tải một model, vào mục Developer và bật Start Server.",
      "Chép tên model vào ô bên dưới. Không cần khóa API.",
    ],
    body: { ...LOCAL, base_url: "http://localhost:1234/v1" },
  },
  {
    id: "other",
    label: "Khác (vLLM, gateway công ty...)",
    tag: "Chạy trên máy",
    hint: "Bất kỳ máy chủ có endpoint kiểu OpenAI",
    needsKey: false,
    models: [],
    modelHint: "Tên model theo máy chủ của bạn.",
    steps: ["Nhập địa chỉ máy chủ kết thúc bằng /v1. Nếu máy chủ yêu cầu khóa thì dán vào ô Khóa API."],
    body: { ...LOCAL, base_url: "http://localhost:8000/v1", prompt_cache: "automatic_prefix", max_concurrency: 2 },
  },
];

function firstSource(): Source {
  const first = SOURCES[0];
  if (!first) throw new Error("thiếu nguồn LLM");
  return first;
}

export const DEFAULT_SOURCE = firstSource();

export function sourceById(id: string): Source {
  return SOURCES.find((s) => s.id === id) ?? DEFAULT_SOURCE;
}

const GUESS: [RegExp, SourceId][] = [
  [/11434/, "ollama"],
  [/1234/, "lmstudio"],
  [/api\.openai\.com/, "openai"],
];

export function guessSource(profile: LlmProfile): SourceId {
  if (profile.adapter === "anthropic") return "claude";
  const hit = GUESS.find(([pattern]) => pattern.test(profile.base_url ?? ""));
  return hit ? hit[1] : "other";
}

export function hostForContainer(url: string | null, inContainer: boolean): string | null {
  if (!url || !inContainer) return url;
  return url.replace("//localhost", "//host.docker.internal").replace("//127.0.0.1", "//host.docker.internal");
}

export function suggestName(source: SourceId, model: string): string {
  const slug = model.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  return `${source}-${slug || "model"}`.slice(0, 64);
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
