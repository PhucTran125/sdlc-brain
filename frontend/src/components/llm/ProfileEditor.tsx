"use client";

import { useState } from "react";
import { api, type LlmProfile, type LlmSettings, problemText, type ProfileBody } from "@/lib/api";
import { bodyFromProfile, DEFAULT_PRESET, PRESETS, presetById } from "@/lib/llmPresets";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { Alert } from "../ui/Feedback";
import { Field, Select } from "../ui/Field";
import { CapabilityFields, IdentityFields, KeyFields, PricingFields, type Setter } from "./ProfileFields";

type Props = {
  open: boolean;
  editing: LlmProfile | null;
  settings: LlmSettings;
  onClose: () => void;
  onSaved: () => void;
};

const FIRST = DEFAULT_PRESET;

function initialBody(editing: LlmProfile | null): ProfileBody {
  return editing ? bodyFromProfile(editing) : FIRST.body;
}

async function send(editing: LlmProfile | null, name: string, body: ProfileBody): Promise<string | null> {
  const payload = { ...body, api_key: body.api_key?.trim() || null };
  const result = editing
    ? await api.PUT("/api/llm/profiles/{name}", { params: { path: { name: editing.name } }, body: payload })
    : await api.POST("/api/llm/profiles", { body: { ...payload, name } });
  return result.error ? problemText(result.error) : null;
}

export function ProfileEditor({ open, editing, settings, onClose, onSaved }: Props) {
  const [name, setName] = useState(editing?.name ?? FIRST.name);
  const [body, setBody] = useState<ProfileBody>(initialBody(editing));
  const [presetId, setPresetId] = useState(FIRST.id);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set: Setter = (key, value) => setBody((b) => ({ ...b, [key]: value }));

  function applyPreset(id: string) {
    const preset = presetById(id);
    if (!preset) return;
    setPresetId(id);
    setName(preset.name);
    setBody(preset.body);
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const failure = await send(editing, name, body);
    setBusy(false);
    if (failure) return setError(failure);
    onSaved();
  }

  return (
    <Dialog open={open} title={editing ? `Sửa profile ${editing.name}` : "Thêm profile AI"} onClose={onClose}>
      <form onSubmit={save} className="space-y-5">
        <Alert message={error} />
        {editing ? null : (
          <Field id="preset" label="Bắt đầu từ mẫu" hint={presetById(presetId)?.hint}>
            <Select id="preset" value={presetId} onChange={(e) => applyPreset(e.target.value)}>
              {PRESETS.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
            </Select>
          </Field>
        )}
        <IdentityFields body={body} set={set} name={name} onName={setName} locked={!!editing} />
        <KeyFields body={body} set={set} editing={editing} canStore={settings.can_store_keys} />
        <CapabilityFields body={body} set={set} />
        <PricingFields body={body} set={set} />
        <div className="flex justify-end gap-3">
          <Button variant="ghost" onClick={onClose}>Hủy</Button>
          <Button type="submit" disabled={busy}>{editing ? "Lưu thay đổi" : "Thêm profile"}</Button>
        </div>
      </form>
    </Dialog>
  );
}
