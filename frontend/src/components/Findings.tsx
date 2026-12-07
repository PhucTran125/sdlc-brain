"use client";

import type { Finding } from "@/lib/api";

type Props = { findings: Finding[]; onSegment: (id: string) => void };

function kind(f: Finding): { label: string; tone: string } {
  if (f.demoted) return { label: "Cảnh báo (không xác minh được trích dẫn)", tone: "warn" };
  return f.severity === "blocker" ? { label: "Lỗi chặn", tone: "bad" } : { label: "Cảnh báo", tone: "warn" };
}

export function FindingsView({ findings, onSegment }: Props) {
  if (findings.length === 0) return <p role="status">Guard không phát hiện vấn đề nào.</p>;
  const ordered = [...findings].sort((a, b) => Number(b.severity === "blocker" && !b.demoted) - Number(a.severity === "blocker" && !a.demoted));
  return (
    <table>
      <caption className="vh">Phát hiện của guard</caption>
      <thead>
        <tr><th scope="col">Mức</th><th scope="col">Tiêu chí</th><th scope="col">Mục</th><th scope="col">Mô tả</th><th scope="col">Người sửa</th><th scope="col">Nguồn</th></tr>
      </thead>
      <tbody>
        {ordered.map((f) => {
          const { label, tone } = kind(f);
          return (
            <tr key={f.id}>
              <td><span className={`badge ${tone}`}>{label}</span></td>
              <td>{f.criterion} ({f.method === "llm" ? "LLM" : "máy"})</td>
              <td>{f.item ?? "-"}</td>
              <td>
                {f.message}
                {f.suggested_fix ? <><br /><span className="muted">Gợi ý: {f.suggested_fix}</span></> : null}
              </td>
              <td>{f.fix_by === "ba" ? "BA" : "Extractor"}</td>
              <td>
                {f.segment_id ? (
                  <button type="button" className="secondary" onClick={() => onSegment(f.segment_id ?? "")}>
                    Xem {f.segment_id}
                  </button>
                ) : "-"}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
