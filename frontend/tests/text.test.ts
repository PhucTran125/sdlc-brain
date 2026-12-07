import { describe, expect, it } from "vitest";
import { itemsCiting, splitSegmentTags, TERMINAL } from "../src/lib/text";

describe("splitSegmentTags", () => {
  it("tách thẻ đoạn nguồn khỏi văn bản", () => {
    expect(splitSegmentTags("Đơn trên 5 triệu [S-0008] cần duyệt")).toEqual([
      { kind: "text", text: "Đơn trên 5 triệu " },
      { kind: "segment", id: "S-0008" },
      { kind: "text", text: " cần duyệt" },
    ]);
  });
  it("giữ nguyên dòng không có thẻ", () => {
    expect(splitSegmentTags("không có thẻ")).toEqual([{ kind: "text", text: "không có thẻ" }]);
  });
  it("không nhận thẻ sai định dạng", () => {
    expect(splitSegmentTags("[S-1] [abc]")).toEqual([{ kind: "text", text: "[S-1] [abc]" }]);
  });
});

describe("itemsCiting", () => {
  const items = [
    { kb_id: "RULE-0001", sources: [{ segment_id: "S-0001" }, { segment_id: "S-0002" }] },
    { kb_id: "FEAT-0001", sources: [{ segment_id: "S-0002" }] },
  ];
  it("trả các mục trích đoạn nguồn", () => {
    expect(itemsCiting(items, "S-0002")).toEqual(["RULE-0001", "FEAT-0001"]);
    expect(itemsCiting(items, "S-0001")).toEqual(["RULE-0001"]);
    expect(itemsCiting(items, "S-9")).toEqual([]);
  });
});

describe("TERMINAL", () => {
  it("chứa các trạng thái kết thúc", () => {
    expect(TERMINAL.has("processing")).toBe(false);
    expect(TERMINAL.has("needs_ba")).toBe(true);
  });
});
