"use client";

import { Save } from "lucide-react";
import { useState } from "react";
import { api, type LlmSettings, problemText } from "@/lib/api";
import { Button } from "../ui/Button";
import { Card, CardHead } from "../ui/Card";
import { Alert, Notice } from "../ui/Feedback";
import { Field, Select, Switch } from "../ui/Field";

type Props = { settings: LlmSettings; onSaved: () => void };

const ROLES = [
  { key: "extractor", label: "Extractor (bắt buộc)", hint: "Đọc tài liệu và viết các mục tri thức. Cần model làm tốt JSON có cấu trúc." },
  { key: "guard_llm", label: "Guard LLM", hint: "Chấm độc lập bản chuẩn hóa. Nên khác model với extractor; để trống thì chỉ chạy guard máy." },
  { key: "light", label: "Tác vụ nhẹ (tùy chọn)", hint: "Dự phòng cho các việc nhỏ." },
] as const;

export function RolesCard({ settings, onSaved }: Props) {
  const [chosen, setChosen] = useState({ extractor: settings.extractor ?? "", guard_llm: settings.guard_llm ?? "", light: settings.light ?? "" });
  const [localOnly, setLocalOnly] = useState(settings.local_only);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const same = chosen.extractor !== "" && chosen.extractor === chosen.guard_llm;

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    const { error: err } = await api.PUT("/api/llm/roles", {
      body: {
        extractor: chosen.extractor || null,
        guard_llm: chosen.guard_llm || null,
        light: chosen.light || null,
        local_only: localOnly,
      },
    });
    if (err) return setError(problemText(err));
    setSaved(true);
    onSaved();
  }

  return (
    <Card aria-labelledby="vai-tro">
      <CardHead id="vai-tro" title="Gán model cho vai trò" hint="Mỗi vai trò dùng một profile ở danh sách bên dưới." />
      <form onSubmit={save} className="space-y-4">
        <Alert message={error} />
        <div className="grid gap-4 lg:grid-cols-3">
          {ROLES.map(({ key, label, hint }) => (
            <Field key={key} id={`role-${key}`} label={label} hint={hint}>
              <Select id={`role-${key}`} disabled={!settings.is_admin} value={chosen[key]} onChange={(e) => setChosen({ ...chosen, [key]: e.target.value })}>
                <option value="">{key === "extractor" ? "Chưa chọn" : "Không dùng"}</option>
                {settings.profiles.map((p) => <option key={p.name} value={p.name}>{p.name} ({p.model})</option>)}
              </Select>
            </Field>
          ))}
        </div>
        {same ? (
          <Notice kind="warn">Extractor và guard đang dùng cùng một profile, nên guard dễ lặp lại sai sót của extractor. Khuyến nghị chọn model khác.</Notice>
        ) : null}
        <Switch
          id="local-only"
          label="Chỉ dùng model local (local_only)"
          hint="Từ chối mọi profile gửi dữ liệu ra ngoài. Bật khi khách yêu cầu dữ liệu không rời hạ tầng."
          checked={localOnly}
          onChange={setLocalOnly}
        />
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={!settings.is_admin || chosen.extractor === ""}>
            <Save aria-hidden className="size-4" />
            Lưu vai trò
          </Button>
          {saved ? <span role="status" className="text-sm text-ok-fg">Đã lưu.</span> : null}
        </div>
      </form>
    </Card>
  );
}
