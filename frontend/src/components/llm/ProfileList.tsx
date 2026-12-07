"use client";

import { Cloud, HardDrive, Pencil, PlugZap, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, type LlmProfile, problemText, type TestResult } from "@/lib/api";
import { STRUCTURED_LABEL } from "@/lib/llmPresets";
import { Pill } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Alert, Notice } from "../ui/Feedback";

type Props = {
  profiles: LlmProfile[];
  roles: Record<string, string | null>;
  canEdit: boolean;
  onEdit: (profile: LlmProfile) => void;
  onChanged: () => void;
};

const contextText = (n: number) => (n >= 1_000_000 ? `${n / 1_000_000}M` : `${Math.round(n / 1024)}K`);

function KeyPill({ profile }: { profile: LlmProfile }) {
  if (profile.key === "stored") return <Pill tone="ok">Khóa đã lưu {profile.key_hint}</Pill>;
  if (profile.key === "env") return <Pill tone="info">Khóa từ biến {profile.api_key_env}</Pill>;
  return <Pill>Không dùng khóa</Pill>;
}

function TestOutcome({ result }: { result: TestResult }) {
  if (!result.ok) {
    return <Notice kind="error"><strong>Kết nối thất bại</strong> sau {result.latency_ms} ms: {result.error}</Notice>;
  }
  const structured = result.structured_ok === false;
  return (
    <Notice kind={structured ? "warn" : "ok"} live>
      <strong>Kết nối được</strong> ({result.latency_ms} ms, model {result.model}).
      {result.structured_ok === true ? " Đầu ra có cấu trúc hoạt động." : null}
      {structured ? ` ${result.error ?? "Đầu ra có cấu trúc lỗi."}` : null}
    </Notice>
  );
}

function ProfileCard({ profile, roles, canEdit, onEdit, onChanged }: Props & { profile: LlmProfile }) {
  const [busy, setBusy] = useState<"test" | "delete" | null>(null);
  const [result, setResult] = useState<TestResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const used = Object.entries(roles).filter(([, name]) => name === profile.name).map(([role]) => role);

  async function test() {
    setBusy("test");
    setResult(null);
    setError(null);
    const { data, error: err } = await api.POST("/api/llm/profiles/{name}/test", { params: { path: { name: profile.name } } });
    setBusy(null);
    if (err || !data) return setError(problemText(err));
    setResult(data);
  }

  async function remove() {
    if (!window.confirm(`Xóa profile ${profile.name}?`)) return;
    setBusy("delete");
    const { error: err } = await api.DELETE("/api/llm/profiles/{name}", { params: { path: { name: profile.name } } });
    setBusy(null);
    if (err) return setError(problemText(err));
    onChanged();
  }

  return (
    <Card aria-label={`Profile ${profile.name}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="flex flex-wrap items-center gap-2 font-semibold">
            {profile.name}
            {used.map((role) => <Pill key={role} tone="info">{role}</Pill>)}
          </h3>
          <p className="mt-0.5 font-mono text-sm text-muted">{profile.model}</p>
          {profile.base_url ? <p className="font-mono text-xs text-muted">{profile.base_url}</p> : null}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" disabled={busy !== null || !canEdit} onClick={() => void test()}>
            <PlugZap aria-hidden className="size-4" />
            {busy === "test" ? "Đang kiểm tra..." : "Kiểm tra kết nối"}
          </Button>
          <Button size="sm" variant="secondary" disabled={!canEdit} onClick={() => onEdit(profile)}>
            <Pencil aria-hidden className="size-4" />
            Sửa
          </Button>
          <Button size="sm" variant="danger" disabled={busy !== null || !canEdit} onClick={() => void remove()} aria-label={`Xóa profile ${profile.name}`}>
            <Trash2 aria-hidden className="size-4" />
          </Button>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {profile.data_leaves_premises ? (
          <Pill tone="warn"><Cloud aria-hidden className="size-3" />Dữ liệu gửi ra ngoài</Pill>
        ) : (
          <Pill tone="ok"><HardDrive aria-hidden className="size-3" />Chạy local</Pill>
        )}
        <KeyPill profile={profile} />
        <Pill>{STRUCTURED_LABEL[profile.structured_output] ?? profile.structured_output}</Pill>
        <Pill>{contextText(profile.context_tokens)} ngữ cảnh</Pill>
        {profile.vision ? <Pill tone="info">Đọc ảnh</Pill> : null}
      </div>
      <Alert message={error} />
      {result ? <TestOutcome result={result} /> : null}
    </Card>
  );
}

export function ProfileList(props: Props) {
  return (
    <div className="space-y-4">
      {props.profiles.map((profile) => <ProfileCard key={profile.name} {...props} profile={profile} />)}
    </div>
  );
}
