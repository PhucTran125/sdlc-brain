export const STATUS_LABEL: Record<string, string> = {
  queued: "Đang chờ xử lý",
  processing: "Đang xử lý",
  passed: "Đạt",
  warned: "Đạt, có cảnh báo",
  needs_ba: "Cần BA bổ sung",
  escalated: "Cần người xử lý",
  error: "Lỗi",
  mr_opened: "Đã mở MR",
  merged: "Đã merge",
};

export const VERDICT_LABEL: Record<string, string> = {
  PASS: "Đạt",
  PASS_WITH_WARNINGS: "Đạt, có cảnh báo",
  FAIL: "Chưa đạt",
  ESCALATED: "Chuyển người xử lý",
};

export const TERMINAL = new Set(["passed", "warned", "needs_ba", "escalated", "error", "mr_opened", "merged"]);

export const TYPE_LABEL: Record<string, string> = {
  TERM: "Thuật ngữ",
  ACT: "Tác nhân",
  PROC: "Quy trình",
  ENT: "Thực thể",
  RULE: "Quy tắc",
  FEAT: "Tính năng",
  TC: "Test case",
  Q: "Câu hỏi",
};

export type Piece = { kind: "text"; text: string } | { kind: "segment"; id: string };

const TAG = /\[(S-\d{4,})\]/g;

export function splitSegmentTags(line: string): Piece[] {
  const pieces: Piece[] = [];
  let last = 0;
  for (const match of line.matchAll(TAG)) {
    const start = match.index ?? 0;
    if (start > last) pieces.push({ kind: "text", text: line.slice(last, start) });
    pieces.push({ kind: "segment", id: match[1] ?? "" });
    last = start + match[0].length;
  }
  if (last < line.length) pieces.push({ kind: "text", text: line.slice(last) });
  return pieces;
}

export function itemsCiting(items: { kb_id: string; sources: { segment_id: string }[] }[], segmentId: string): string[] {
  return items.filter((item) => item.sources.some((s) => s.segment_id === segmentId)).map((item) => item.kb_id);
}

export function money(value: number): string {
  return `${value.toFixed(4)} USD`;
}

export function dateText(iso: string): string {
  return new Date(iso).toLocaleString("vi-VN", { dateStyle: "medium", timeStyle: "short" });
}
