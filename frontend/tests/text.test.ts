import { describe, expect, it } from "vitest";
import { bodyLines, itemsCiting, splitInline, TERMINAL, matches } from "../src/lib/text";

describe("splitInline", () => {
  it("tách thẻ đoạn nguồn khỏi văn bản", () => {
    expect(splitInline("Đơn trên 5 triệu [S-0008] cần duyệt")).toEqual([
      { kind: "text", text: "Đơn trên 5 triệu " },
      { kind: "segment", id: "S-0008" },
      { kind: "text", text: " cần duyệt" },
    ]);
  });
  it("giữ nguyên dòng không có thẻ", () => {
    expect(splitInline("không có thẻ")).toEqual([{ kind: "text", text: "không có thẻ" }]);
  });
  it("không nhận thẻ sai định dạng", () => {
    expect(splitInline("[S-1] [abc]")).toEqual([{ kind: "text", text: "[S-1] [abc]" }]);
  });
  it("tách chữ đậm và bỏ dấu sao", () => {
    expect(splitInline("- **Given** Đơn nháp [S-0009]")).toEqual([
      { kind: "text", text: "- " },
      { kind: "strong", text: "Given" },
      { kind: "text", text: " Đơn nháp " },
      { kind: "segment", id: "S-0009" },
    ]);
  });
  it("giữ dấu sao không thành cặp", () => {
    expect(splitInline("mật khẩu ** và 2**3")).toEqual([{ kind: "text", text: "mật khẩu ** và 2**3" }]);
  });
});

describe("bodyLines", () => {
  it("bỏ dòng trống và tiêu đề đã hiện ở đầu thẻ", () => {
    expect(bodyLines("\n# đơn nóng\n\n## Định nghĩa\nĐơn cần giao gấp\n", "đơn nóng")).toEqual(["## Định nghĩa", "Đơn cần giao gấp"]);
  });
  it("giữ tiêu đề khác với tên mục", () => {
    expect(bodyLines("# Tên khác\nnội dung", "đơn nóng")).toEqual(["# Tên khác", "nội dung"]);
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

describe("matches", () => {
  it("tìm không cần dấu và không phân biệt hoa thường", () => {
    expect(matches("00123 Đỗ Bùi An", "do bui")).toBe(true);
    expect(matches("00123 Đỗ Bùi An", " 0012 ")).toBe(true);
    expect(matches("00123 Đỗ Bùi An", "bình")).toBe(false);
  });
});
