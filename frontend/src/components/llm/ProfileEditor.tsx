"use client";

import { useState } from "react";
import { api, type LlmProfile, type LlmSettings, problemText, type ProfileBody } from "@/lib/api";
import {
  bodyFromProfile,
  guessSource,
  hostForContainer,
  sourceById,
  suggestName,
  type SourceId,
} from "@/lib/llmPresets";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { Alert, Notice } from "../ui/Feedback";
import { Field, Input, Switch } from "../ui/Field";
import { AdvancedFields, KeyInput, type Setter } from "./ProfileFields";
import { SourcePicker } from "./SourcePicker";

type Props = {
  editing: LlmProfile | null;
  settings: LlmSettings;
  onClose: () => void;
  onSaved: (name: string) => void;
};

function bodyFor(id: SourceId, inContainer: boolean): ProfileBody {
  const body = sourceById(id).body;
  return { ...body, base_url: hostForContainer(body.base_url ?? null, inContainer) };
}

async function send(editing: LlmProfile | null, name: string, body: ProfileBody): Promise<string | null> {
  const payload = { ...body, api_key: body.api_key?.trim() || null };
  const result = editing
    ? await api.PUT("/api/llm/profiles/{name}", { params: { path: { name: editing.name } }, body: payload })
    : await api.POST("/api/llm/profiles", { body: { ...payload, name } });
  return result.error ? problemText(result.error) : null;
}

type Use = { extractor: boolean; guard: boolean };

function ownRoles(settings: LlmSettings) {
  if (settings.source === "file") return { extractor: null, guard_llm: null, light: null, local_only: false };
  return { extractor: settings.extractor, guard_llm: settings.guard_llm, light: settings.light, local_only: settings.local_only };
}

async function assignRoles(settings: LlmSettings, name: string, use: Use): Promise<string | null> {
  const own = ownRoles(settings);
  const wanted = (chosen: boolean, current: string | null) => (chosen ? name : current === name ? null : current);
  const { error } = await api.PUT("/api/llm/roles", {
    body: {
      extractor: wanted(use.extractor, own.extractor),
      guard_llm: wanted(use.guard, own.guard_llm),
      light: own.light,
      local_only: own.local_only,
    },
  });
  return error ? problemText(error) : null;
}

function SourceFields({ id, body, set, settings, editing }: { id: SourceId; body: ProfileBody; set: Setter; settings: LlmSettings; editing: LlmProfile | null }) {
  const source = sourceById(id);
  const local = source.tag === "Chạy trên máy";
  return (
    <div className="space-y-4">
      <div className="rounded-xl bg-surface-2 p-3 text-sm">
        <p className="mb-1 font-medium">Cách nhập</p>
        <ol className="list-decimal space-y-1 pl-5 text-muted">
          {source.steps.map((step) => <li key={step}>{step}</li>)}
        </ol>
      </div>
      <Field id="p-model" label="Tên model" hint={source.modelHint}>
        <Input id="p-model" required list="p-models" value={body.model} onChange={(e) => set("model", e.target.value)} />
        <datalist id="p-models">{source.models.map((m) => <option key={m} value={m} />)}</datalist>
      </Field>
      {local ? (
        <Field
          id="p-url"
          label="Địa chỉ máy chủ"
          hint={settings.in_container ? "Ứng dụng đang chạy trong Docker/OrbStack nên dùng host.docker.internal để gọi máy chủ AI trên máy của bạn." : "Thường giữ nguyên giá trị có sẵn."}
        >
          <Input id="p-url" type="url" required value={body.base_url ?? ""} onChange={(e) => set("base_url", e.target.value || null)} />
        </Field>
      ) : null}
      {source.needsKey || id === "other" ? (
        <KeyInput body={body} set={set} editing={editing} canStore={settings.can_store_keys} optional={!source.needsKey} />
      ) : null}
    </div>
  );
}

export function ProfileEditor({ editing, settings, onClose, onSaved }: Props) {
  const [sourceId, setSourceId] = useState<SourceId>(editing ? guessSource(editing) : "claude");
  const [body, setBody] = useState<ProfileBody>(editing ? bodyFromProfile(editing) : bodyFor("claude", settings.in_container));
  const [name, setName] = useState(editing?.name ?? suggestName("claude", bodyFor("claude", false).model));
  const [nameTouched, setNameTouched] = useState(!!editing);
  const [use, setUse] = useState<Use>({ extractor: ownRoles(settings).extractor === null, guard: false });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set: Setter = (key, value) => setBody((b) => ({ ...b, [key]: value }));
  const finalName = nameTouched ? name : suggestName(sourceId, body.model);

  function pick(id: SourceId) {
    setSourceId(id);
    setBody(bodyFor(id, settings.in_container));
    setNameTouched(false);
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const failure = (await send(editing, finalName, body)) ?? (await assignRoles(settings, finalName, use));
    setBusy(false);
    if (failure) return setError(failure);
    onSaved(finalName);
  }

  return (
    <Dialog open title={editing ? `Sửa AI ${editing.name}` : "Thêm AI"} onClose={onClose}>
      <form onSubmit={save} className="space-y-5">
        <Alert message={error} />
        <SourcePicker value={sourceId} onChange={pick} />
        <SourceFields id={sourceId} body={body} set={set} settings={settings} editing={editing} />
        <fieldset className="space-y-2">
          <legend className="mb-1 text-sm font-medium">Dùng AI này cho</legend>
          <Switch id="use-extractor" label="Chuẩn hóa tài liệu (extractor)" checked={use.extractor} onChange={(v) => setUse({ ...use, extractor: v })} />
          <Switch id="use-guard" label="Chấm độc lập (guard)" hint="Nên dùng model khác với extractor nếu có thể." checked={use.guard} onChange={(v) => setUse({ ...use, guard: v })} />
          {use.extractor && use.guard ? <Notice kind="info">Cùng một model cho cả hai vai trò vẫn chạy được, nhưng guard dễ lặp lại sai sót của extractor.</Notice> : null}
        </fieldset>
        <details className="rounded-xl border border-line p-4">
          <summary className="cursor-pointer text-sm font-semibold">Tùy chọn nâng cao</summary>
          <div className="mt-4">
            <AdvancedFields body={body} set={set} name={finalName} onName={(v) => { setName(v); setNameTouched(true); }} locked={!!editing} />
          </div>
        </details>
        <div className="flex justify-end gap-3">
          <Button variant="ghost" onClick={onClose}>Hủy</Button>
          <Button type="submit" disabled={busy}>{busy ? "Đang lưu..." : "Lưu và kết nối"}</Button>
        </div>
      </form>
    </Dialog>
  );
}
