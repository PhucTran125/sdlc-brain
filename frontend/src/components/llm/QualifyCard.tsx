"use client";

import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { api, type LlmSettings, problemText, type Qualification } from "@/lib/api";
import { dateText } from "@/lib/text";
import { Pill, type Tone } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card, CardHead } from "../ui/Card";
import { Alert, Notice, Spinner } from "../ui/Feedback";
import { Table, Td, Th } from "../ui/Table";

type Props = { settings: LlmSettings; onChanged: () => void };


type Metrics = { recall_blocker?: { llm?: number | null }; false_alarm_rate?: { llm?: number | null }; measured_by_model?: boolean; cost_usd?: number };

const percent = (value: number | null | undefined) => (value == null ? "-" : `${Math.round(value * 100)}%`);

function stateOf(q: Qualification): { label: string; tone: Tone } {
  return q.state === "enabled" ? { label: "Được chặn MR", tone: "ok" } : { label: "Chạy bóng (chỉ cảnh báo)", tone: "warn" };
}

function ResultTable({ rows }: { rows: Qualification[] }) {
  return (
    <Table caption="Kết quả thẩm định theo profile">
      <thead>
        <tr><Th>Profile</Th><Th>Trạng thái</Th><Th>Recall lỗi chặn</Th><Th>Báo nhầm</Th><Th>Chi phí</Th><Th>Lúc</Th></tr>
      </thead>
      <tbody>
        {rows.map((q) => {
          const m = q.results as Metrics;
          const { label, tone } = stateOf(q);
          return (
            <tr key={`${q.profile}-${q.role}`}>
              <Td className="font-medium">{q.profile}</Td>
              <Td><Pill tone={tone}>{label}</Pill></Td>
              <Td>{percent(m.recall_blocker?.llm)}</Td>
              <Td>{percent(m.false_alarm_rate?.llm)}</Td>
              <Td>{m.cost_usd?.toFixed(4) ?? "-"} USD</Td>
              <Td className="text-muted">{dateText(q.at)}</Td>
            </tr>
          );
        })}
      </tbody>
    </Table>
  );
}

function Status({ settings }: { settings: LlmSettings }) {
  return (
    <>
      {settings.demo_mode ? <Notice kind="warn">Đang ở chế độ demo, không thẩm định được. Xóa KB_DEMO_REPLAY để dùng AI thật.</Notice> : null}
      {settings.guard_llm === null && !settings.demo_mode ? <Notice kind="info">Chưa gán profile cho vai trò guard LLM.</Notice> : null}
      {settings.qualify_pending ? <Spinner label="Đang thẩm định, có thể mất vài phút..." /> : null}
      {settings.qualify_error ? <Notice kind="error">Lần thẩm định gần nhất lỗi: {settings.qualify_error}</Notice> : null}
    </>
  );
}

export function QualifyCard({ settings, onChanged }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ready = settings.guard_llm !== null && !settings.demo_mode && settings.is_admin;

  async function run() {
    const ok = window.confirm(
      `Thẩm định gọi model ${settings.guard_llm} nhiều lần trên bộ lỗi cài sẵn và có thể tốn tiền. Chạy?`,
    );
    if (!ok) return;
    setError(null);
    setBusy(true);
    const { error: err } = await api.POST("/api/llm/qualify");
    setBusy(false);
    if (err) return setError(problemText(err));
    onChanged();
  }

  return (
    <Card aria-labelledby="tham-dinh">
      <CardHead
        id="tham-dinh"
        title="Thẩm định guard LLM"
        hint="Model chỉ được chặn MR khi đạt recall lỗi chặn ≥ 90% và báo nhầm ≤ 10% trên bộ lỗi cài sẵn. Trước đó phát hiện của nó chỉ là cảnh báo."
        action={
          <Button disabled={!ready || busy || settings.qualify_pending} onClick={() => void run()}>
            <ShieldCheck aria-hidden className="size-4" />
            Chạy thẩm định
          </Button>
        }
      />
      <Alert message={error} />
      <Status settings={settings} />
      {settings.qualifications.length === 0 ? (
        <p className="text-sm text-muted">Chưa có kết quả thẩm định nào.</p>
      ) : (
        <ResultTable rows={settings.qualifications} />
      )}
    </Card>
  );
}
