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
  await expect(page.getByRole("heading", { level: 1, name: "Duyệt đơn demo" })).toBeVisible();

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
  const result = page.getByRole("region", { name: "Các mục tri thức đã chuẩn hóa" });
  await expect(result).not.toContainText("**");
  await expect(result.locator("strong", { hasText: "Given" }).first()).toBeVisible();
  await expect(page.locator("#item-TERM-don-nong").getByRole("heading", { name: "đơn nóng" })).toHaveCount(1);

  await page.getByRole("tab", { name: "Báo cáo guard" }).click();
  await expect(page.getByRole("table", { name: "Phát hiện của guard" })).toBeVisible();
  await expectAccessible(page, "báo cáo guard");

  await page.getByRole("tab", { name: /Câu hỏi cho BA/ }).click();
  await expect(page.getByText("Ngưỡng 5 triệu tính trước hay sau thuế").first()).toBeVisible();
  await expectAccessible(page, "câu hỏi cho BA");

  const openMr = page.getByRole("button", { name: "Mở MR để BA duyệt trên Git" });
  await expect(page.getByText("Dự án chưa có kho tri thức trên Git")).toBeVisible();
  await expect(openMr).toHaveCount(0);
  const batch = page.url();
  await page.getByRole("link", { name: "Cài kho Git" }).click();
  await page.getByLabel("Kho (ví dụ nhom/kb-tri-thuc)").fill("nhom/kb");
  await page.getByRole("button", { name: "Lưu", exact: true }).click();
  await expect(page.getByText("Đã lưu cấu hình Git.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Kho (ví dụ nhom/kb-tri-thuc)")).toHaveValue("nhom/kb");
  await page.goto(batch);
  await expect(openMr).toBeEnabled();
  await page.getByRole("link", { name: "Duyệt đơn demo" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Duyệt đơn demo" })).toBeVisible();
});

for (const width of [320, 375]) {
  test(`thanh menu nằm gọn một dòng ở màn hình ${width}px, kể cả khi đã đăng nhập`, async ({ page }) => {
    await page.route("**/api/auth/me", (route) => route.fulfill({ json: { user: "an", auth_mode: "oauth", is_admin: true, ai_mode: "none" } }));
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Đăng xuất" })).toBeVisible();
    await expect(page.getByText("Quản trị", { exact: true })).toBeHidden();
    for (const name of ["Dự án"]) {
      const link = page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name });
      expect((await link.boundingBox())?.height).toBeLessThanOrEqual(44);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await expectAccessible(page, `menu ${width}px`);
  });

  test(`trang dự án không tràn ngang ở màn hình ${width}px`, async ({ page }) => {
    const created = await page.request.post("/api/projects", { data: { name: "Dự án trên điện thoại" } });
    const { id } = (await created.json()) as { id: number };
    await page.setViewportSize({ width, height: 800 });
    await page.goto(`/projects/${id}`);
    await expect(page.getByRole("heading", { level: 1, name: "Dự án trên điện thoại" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Lưu", exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}

test("file sai định dạng bị từ chối rõ ràng", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Tên dự án mới").fill("Dự án lỗi");
  await page.getByRole("button", { name: "Tạo dự án" }).click();
  await page.getByRole("link", { name: "Dự án lỗi" }).first().click();
  await page.setInputFiles("#chon-file", { name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ\u0000\u0001") });
  await expect(page.getByRole("region", { name: "Thêm tài liệu" }).getByRole("alert")).toContainText(/không|hỗ trợ|nhị phân/i);
});

test("báo rõ đang ở chế độ demo, giao diện tối vẫn đạt trợ năng", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Chế độ demo: kết quả là mẫu ghi sẵn")).toBeVisible();
  await expect(page.getByRole("link", { name: "Cài đặt AI" })).toHaveCount(0);
  await page.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.waitForTimeout(400);
  await expectAccessible(page, "trang dự án (tối)");
});
