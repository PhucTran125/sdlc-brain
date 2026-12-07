"use client";

import { KeyRound } from "lucide-react";
import type { LlmProfile, ProfileBody } from "@/lib/api";
import { CACHE_LABEL, STRUCTURED_LABEL } from "@/lib/llmPresets";
import { Notice } from "../ui/Feedback";
import { Field, Input, Select, Switch } from "../ui/Field";

export type Setter = <K extends keyof ProfileBody>(key: K, value: ProfileBody[K]) => void;
type Props = { body: ProfileBody; set: Setter };

const numberOr = (value: string, fallback: number) => (value === "" ? fallback : Number(value));

type IdentityProps = Props & { name: string; onName: (value: string) => void; locked: boolean };

export function IdentityFields({ body, set, name, onName, locked }: IdentityProps) {
  const cloud = body.adapter === "anthropic";
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Field id="p-name" label="Tên profile" hint="Chữ thường, số, dấu - . _">
        <Input id="p-name" required disabled={locked} pattern="[a-z0-9][a-z0-9._-]{0,63}" value={name} onChange={(e) => onName(e.target.value)} />
      </Field>
      <Field id="p-adapter" label="Loại kết nối">
        <Select id="p-adapter" value={body.adapter} onChange={(e) => set("adapter", e.target.value as ProfileBody["adapter"])}>
          <option value="anthropic">Anthropic (Claude)</option>
          <option value="openai_compatible">Tương thích OpenAI (Ollama, vLLM, ...)</option>
        </Select>
      </Field>
      <Field id="p-model" label="Model">
        <Input id="p-model" required value={body.model} onChange={(e) => set("model", e.target.value)} />
      </Field>
      <Field id="p-url" label={cloud ? "Base URL (tùy chọn)" : "Base URL"} hint="Ví dụ http://localhost:11434/v1">
        <Input id="p-url" type="url" required={!cloud} value={body.base_url ?? ""} onChange={(e) => set("base_url", e.target.value || null)} />
      </Field>
    </div>
  );
}

type KeyProps = Props & { editing: LlmProfile | null; canStore: boolean };

export function KeyFields({ body, set, editing, canStore }: KeyProps) {
  const stored = editing?.key === "stored";
  return (
    <fieldset className="space-y-3 rounded-xl border border-line p-4">
      <legend className="flex items-center gap-2 px-1 text-sm font-semibold">
        <KeyRound aria-hidden className="size-4" />
        Khóa API
      </legend>
      {canStore ? null : (
        <Notice kind="warn">
          Máy chủ chưa đặt <code>KB_SECRET_KEY</code> (≥ 32 ký tự) nên chưa lưu được khóa trong ứng dụng. Dùng ô biến môi trường bên dưới, hoặc đặt <code>KB_SECRET_KEY</code> rồi khởi động lại.
        </Notice>
      )}
      <Field
        id="p-key"
        label="Khóa API"
        hint={stored ? `Đang lưu khóa ${editing?.key_hint ?? ""}. Để trống để giữ nguyên.` : "Được mã hóa trước khi lưu và không bao giờ hiển thị lại."}
      >
        <Input id="p-key" type="password" autoComplete="off" disabled={!canStore} value={body.api_key ?? ""} onChange={(e) => set("api_key", e.target.value)} />
      </Field>
      {stored ? <Switch id="p-clear" label="Xóa khóa đã lưu" checked={body.clear_key} onChange={(v) => set("clear_key", v)} /> : null}
      <Field id="p-env" label="Hoặc tên biến môi trường chứa khóa" hint="Dùng khi khóa nằm ở máy chủ, ví dụ ANTHROPIC_API_KEY. Ollama thường không cần khóa.">
        <Input id="p-env" pattern="[A-Za-z_][A-Za-z0-9_]*" value={body.api_key_env ?? ""} onChange={(e) => set("api_key_env", e.target.value || null)} />
      </Field>
    </fieldset>
  );
}

export function CapabilityFields({ body, set }: Props) {
  return (
    <fieldset className="space-y-4 rounded-xl border border-line p-4">
      <legend className="px-1 text-sm font-semibold">Khả năng của model</legend>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="p-so" label="Đầu ra có cấu trúc">
          <Select id="p-so" value={body.structured_output} onChange={(e) => set("structured_output", e.target.value as ProfileBody["structured_output"])}>
            {Object.entries(STRUCTURED_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        </Field>
        <Field id="p-cache" label="Cache prompt">
          <Select id="p-cache" value={body.prompt_cache} onChange={(e) => set("prompt_cache", e.target.value as ProfileBody["prompt_cache"])}>
            {Object.entries(CACHE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        </Field>
        <Field id="p-ctx" label="Cửa sổ ngữ cảnh (token)">
          <Input id="p-ctx" type="number" min={1024} value={body.context_tokens} onChange={(e) => set("context_tokens", numberOr(e.target.value, 32768))} />
        </Field>
        <Field id="p-conc" label="Số yêu cầu song song">
          <Input id="p-conc" type="number" min={1} max={64} value={body.max_concurrency} onChange={(e) => set("max_concurrency", numberOr(e.target.value, 2))} />
        </Field>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Switch id="p-leaves" label="Dữ liệu rời khỏi máy/mạng nội bộ" hint="Tắt cho model local. Khi bật local_only, profile này bị từ chối." checked={body.data_leaves_premises} onChange={(v) => set("data_leaves_premises", v)} />
        <Switch id="p-vision" label="Đọc được ảnh (vision)" checked={body.vision} onChange={(v) => set("vision", v)} />
        <Switch id="p-sampling" label="Nhận tham số lấy mẫu" hint="Claude Sonnet 5.5 trả lỗi 400 nếu gửi temperature, hãy tắt." checked={body.sampling_params} onChange={(v) => set("sampling_params", v)} />
        <Switch id="p-refusal" label="Tự thử lại khi model từ chối" checked={body.refusal_fallback} onChange={(v) => set("refusal_fallback", v)} />
      </div>
    </fieldset>
  );
}

const PRICES = [
  ["input_per_mtok", "Giá token vào (USD / 1 triệu)"],
  ["output_per_mtok", "Giá token ra (USD / 1 triệu)"],
  ["cache_read_per_mtok", "Giá đọc cache (USD / 1 triệu)"],
  ["cache_write_per_mtok", "Giá ghi cache (USD / 1 triệu)"],
] as const;

export function PricingFields({ body, set }: Props) {
  return (
    <details className="rounded-xl border border-line p-4">
      <summary className="cursor-pointer text-sm font-semibold">Thời gian chờ và đơn giá (tùy chọn)</summary>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <Field id="p-timeout" label="Thời gian chờ (giây)">
          <Input id="p-timeout" type="number" min={5} max={3600} value={body.timeout_s} onChange={(e) => set("timeout_s", numberOr(e.target.value, 300))} />
        </Field>
        <span />
        {PRICES.map(([key, label]) => (
          <Field key={key} id={`p-${key}`} label={label}>
            <Input id={`p-${key}`} type="number" min={0} step="0.01" value={body[key]} onChange={(e) => set(key, numberOr(e.target.value, 0))} />
          </Field>
        ))}
      </div>
      <p className="mt-3 text-xs text-muted">Đơn giá dùng để tính chi phí và ngân sách mỗi lô; để 0 cho model local.</p>
    </details>
  );
}
