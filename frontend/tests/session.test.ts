import { describe, expect, it } from "vitest";
import { nextScreen, safeReturn } from "../src/lib/session";

describe("nextScreen", () => {
  it("đưa về đăng nhập khi phiên không còn", () => {
    expect(nextScreen(401, undefined)).toBe("login");
  });
  it("đưa tới màn đổi mật khẩu khi đang dùng mật khẩu tạm", () => {
    expect(nextScreen(403, "password_change_required")).toBe("password");
  });
  it("giữ nguyên trang với lỗi khác", () => {
    expect(nextScreen(403, undefined)).toBeNull();
    expect(nextScreen(404, undefined)).toBeNull();
    expect(nextScreen(409, "git_token_required")).toBeNull();
  });
});

describe("safeReturn", () => {
  it("chỉ nhận đường dẫn trong ứng dụng", () => {
    expect(safeReturn("/submissions/3")).toBe("/submissions/3");
    for (const bad of ["https://ke-xau.test", "//ke-xau.test", "/\\ke-xau.test", "javascript:alert(1)", "", null]) {
      expect(safeReturn(bad)).toBeNull();
    }
  });
});
