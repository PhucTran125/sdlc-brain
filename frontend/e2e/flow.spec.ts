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

test("cài đặt AI: nhập cấu hình, thêm profile, giao diện tối vẫn đạt trợ năng", async ({ page }) => {
  await page.goto("/settings/llm");
  await expect(page.getByRole("heading", { name: "Cài đặt AI" })).toBeVisible();
  await expect(page.getByText("chế độ demo")).toBeVisible();
  await page.getByRole("button", { name: "Nhập vào ứng dụng để chỉnh sửa" }).click();
  await expect(page.getByRole("heading", { name: /Profile \(/ })).toBeVisible();
  await expectAccessible(page, "cài đặt AI");

  await page.getByRole("button", { name: "Thêm profile" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Bắt đầu từ mẫu").selectOption("ollama");
  await dialog.getByLabel("Tên profile").fill("ollama-may-toi");
  await expectAccessible(page, "hộp thoại thêm profile");
  await dialog.getByRole("button", { name: "Thêm profile" }).click();
  await expect(page.getByRole("region", { name: "Profile ollama-may-toi" })).toBeVisible();
  await expect(page.getByText("Chạy local").first()).toBeVisible();

  await page.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.waitForTimeout(400);
  await expectAccessible(page, "cài đặt AI (tối)");
  await page.goto("/");
  await expectAccessible(page, "trang dự án (tối)");
});
