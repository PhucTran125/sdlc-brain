"use client";

import { ShieldCheck } from "lucide-react";
import type { Finding } from "@/lib/api";
import { Pill, type Tone } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Empty } from "./ui/Feedback";
import { Table, Td, Th } from "./ui/Table";

type Props = { findings: Finding[]; onSegment: (id: string) => void };

function kind(f: Finding): { label: string; tone: Tone } {
  if (f.demoted) return { label: "Cảnh báo (không xác minh được trích dẫn)", tone: "warn" };
  return f.severity === "blocker" ? { label: "Lỗi chặn", tone: "bad" } : { label: "Cảnh báo", tone: "warn" };
}

const rank = (f: Finding) => Number(f.severity === "blocker" && !f.demoted);

export function FindingsView({ findings, onSegment }: Props) {
  if (findings.length === 0) {
    return <Empty icon={ShieldCheck} title="Guard không phát hiện vấn đề nào" />;
  }
  const ordered = [...findings].sort((a, b) => rank(b) - rank(a));
  return (
    <Table caption="Phát hiện của guard">
      <thead>
        <tr><Th>Mức</Th><Th>Tiêu chí</Th><Th>Mục</Th><Th>Mô tả</Th><Th>Người sửa</Th><Th>Nguồn</Th></tr>
      </thead>
      <tbody>
        {ordered.map((f) => {
          const { label, tone } = kind(f);
          return (
            <tr key={f.id}>
              <Td><Pill tone={tone}>{label}</Pill></Td>
              <Td className="whitespace-nowrap">{f.criterion} <span className="text-muted">({f.method === "llm" ? "LLM" : "máy"})</span></Td>
              <Td>{f.item ?? "-"}</Td>
              <Td>
                {f.message}
                {f.suggested_fix ? <span className="mt-1 block text-muted">Gợi ý: {f.suggested_fix}</span> : null}
              </Td>
              <Td>{f.fix_by === "ba" ? "BA" : "Extractor"}</Td>
              <Td>
                {f.segment_id ? (
                  <Button size="sm" variant="secondary" onClick={() => onSegment(f.segment_id ?? "")}>
                    Xem {f.segment_id}
                  </Button>
                ) : "-"}
              </Td>
            </tr>
          );
        })}
      </tbody>
    </Table>
  );
}
