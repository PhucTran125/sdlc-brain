import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { fileURLToPath } from "node:url";

const intake = fileURLToPath(new URL("../../samples/synthetic/intake.md", import.meta.url));
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function expectAccessible(page: Page, label: string) {
  const result = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const summary = result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
  expect(summary, `Vi phạm trợ năng ở ${label}`).toEqual([]);
}

test("BA đẩy tài liệu, xem đối chiếu và báo cáo guard", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Dự án" })).toBeVisible();
  await expectAccessible(page, "trang dự án");

  await page.getByLabel("Tên dự án mới").fill("Duyệt đơn demo");
  await page.getByRole("button", { name: "Tạo dự án" }).click();
  await page.getByRole("link", { name: "Duyệt đơn demo" }).first().click();
  await expect(page.getByRole("heading", { name: "Hộp tiếp nhận" })).toBeVisible();

  await page.setInputFiles("#chon-file", intake);
  await expect(page.getByRole("cell", { name: "Đã đọc" })).toBeVisible();
  await expectAccessible(page, "hộp tiếp nhận");

  await page.getByLabel("Tên lô chuẩn hóa").fill("Lô thử");
  await page.getByRole("button", { name: /Chuẩn hóa 1 file/ }).click();
  await expect(page.getByText("Đạt, có cảnh báo").first()).toBeVisible({ timeout: 45_000 });

  await expect(page.getByRole("heading", { name: "Bản chuẩn hóa" })).toBeVisible();
  const segment = page.locator("[data-seg]").first();
  await segment.click();
  await expect(segment).toHaveAttribute("aria-pressed", "true");
  await page.locator("[data-item-pick]").first().click();
  await expect(page.locator("[data-item][data-on]")).toHaveCount(1);
  await expect(page.locator("[data-seg][data-on]").first()).toBeVisible();
  await expectAccessible(page, "đối chiếu hai bên");

  await page.getByRole("tab", { name: "Báo cáo guard" }).click();
  await expect(page.getByRole("table", { name: "Phát hiện của guard" })).toBeVisible();
  await expectAccessible(page, "báo cáo guard");

  await page.getByRole("tab", { name: /Câu hỏi cho BA/ }).click();
  await expect(page.getByText("Ngưỡng 5 triệu tính trước hay sau thuế").first()).toBeVisible();
  await expectAccessible(page, "câu hỏi cho BA");
});

test("file sai định dạng bị từ chối rõ ràng", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Tên dự án mới").fill("Dự án lỗi");
  await page.getByRole("button", { name: "Tạo dự án" }).click();
  await page.getByRole("link", { name: "Dự án lỗi" }).first().click();
  await page.setInputFiles("#chon-file", { name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ\u0000\u0001") });
  await expect(page.getByRole("region", { name: "Thêm tài liệu" }).getByRole("alert")).toContainText(/không|hỗ trợ|nhị phân/i);
});

test("cài đặt AI: chọn nguồn, lưu và kết nối, thanh trạng thái, giao diện tối vẫn đạt trợ năng", async ({ page }) => {
  await page.goto("/settings/llm");
  await expect(page.getByRole("heading", { name: "Cài đặt AI" })).toBeVisible();
  await expect(page.getByText("chế độ demo", { exact: true })).toBeVisible();
  await expect(page.getByText("Chưa có AI nào của bạn")).toBeVisible();
  await expectAccessible(page, "cài đặt AI (chưa có AI)");

  await page.getByRole("button", { name: "Thêm AI của tôi" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.locator("label", { hasText: "Ollama" }).click();
  await expect(dialog.getByLabel("Địa chỉ máy chủ")).toHaveValue("http://localhost:11434/v1");
  await expect(dialog.getByText("ollama pull")).toBeVisible();
  await expect(dialog.getByLabel("Khóa API", { exact: true })).toHaveCount(0);
  await expectAccessible(page, "hộp thoại thêm AI");
  await dialog.getByRole("button", { name: "Lưu và kết nối" }).click();

  await expect(page.getByRole("region", { name: "Profile ollama-qwen3-14b" })).toBeVisible();
  const attempt = page.getByText(/Kết nối “ollama-qwen3-14b” thất bại/);
  await expect(attempt).toBeVisible();
  await page.getByRole("button", { name: "Đóng thông báo kết nối" }).click();
  await expect(attempt).toHaveCount(0);
  const bar = page.locator("[data-state]");
  await expect(bar).toHaveAttribute("data-state", "demo");
  await expect(bar).toContainText("Chế độ demo");
  await expect(page.getByText("Chạy local").first()).toBeVisible();
  await expect(page.getByText("extractor").first()).toBeVisible();
  await page.goto("/");
  await expect(page.locator("[data-state]")).toHaveAttribute("data-state", "demo");

  await page.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.waitForTimeout(400);
  await expectAccessible(page, "cài đặt AI (tối)");
  await page.goto("/");
  await expectAccessible(page, "trang dự án (tối)");
});

test("thanh trạng thái luôn hiện: xanh khi agent kết nối, đỏ khi mất kết nối, đạt trợ năng", async ({ page }) => {
  const agent = { profile: "claude", model: "claude-sonnet-5-5", roles: ["extractor", "guard_llm"], error: null, latency_ms: 30 };
  let state: "connected" | "failed" = "connected";
  await page.route("**/api/llm/status", (route) =>
    route.fulfill({
      json: { demo_mode: false, agents: [{ ...agent, state, error: state === "failed" ? "HTTP 503 từ máy chủ AI" : null }] },
    }),
  );
  await page.goto("/");
  const bar = page.locator("[data-state]");
  await expect(bar).toHaveAttribute("data-state", "connected");
  await expect(bar).toContainText("Đã kết nối: claude (claude-sonnet-5-5)");
  await expect(page.getByRole("button", { name: "Đóng thông báo kết nối" })).toHaveCount(0);
  await expectAccessible(page, "thanh kết nối xanh");

  state = "failed";
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await expect(bar).toHaveAttribute("data-state", "failed");
  await expect(bar).toContainText("HTTP 503 từ máy chủ AI");
  await expect(page.getByRole("alert").filter({ hasText: "Mất kết nối agent" })).toBeVisible();
  await page.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
  await page.waitForTimeout(400);
  await expectAccessible(page, "thanh kết nối đỏ (tối)");
});
