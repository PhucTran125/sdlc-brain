import { expect, test } from "@playwright/test";
import { adminPage, expectAccessible, intake, join, person, project, setPassword, signIn } from "./helpers";

test("từ tạo tài khoản tới merge vào kho", async ({ browser }) => {
  test.setTimeout(150_000);
  const admin = await adminPage(browser);
  await admin.goto("/settings/git-servers");
  await admin.getByLabel("Tên hiển thị").fill("GitLab thử");
  await admin.getByLabel(/^Địa chỉ/).fill("http://127.0.0.1:8099");
  await admin.getByRole("button", { name: "Thêm" }).click();
  await expect(admin.getByRole("cell", { name: "GitLab thử", exact: true })).toBeVisible();
  await expectAccessible(admin, "máy chủ Git");

  await admin.getByRole("link", { name: "Tài khoản", exact: true }).click();
  await admin.getByRole("button", { name: "Tạo tài khoản" }).click();
  await admin.getByLabel("Mã nhân viên").fill("00123");
  await admin.getByLabel("Họ tên").fill("Đỗ Bùi An");
  await admin.getByRole("button", { name: "Tạo và lấy mật khẩu tạm" }).click();
  const temporary = (await admin.getByTestId("mat-khau-tam").textContent()) ?? "";
  await expectAccessible(admin, "mật khẩu tạm");
  await admin.getByRole("button", { name: "Tôi đã lưu lại" }).click();
  await expect(admin.getByRole("row", { name: /00123/ })).toContainText("Chờ đổi mật khẩu tạm");
  await expectAccessible(admin, "tài khoản");

  await admin.goto("/");
  await admin.getByLabel("Tên dự án mới").fill("Duyệt đơn demo");
  await admin.getByRole("button", { name: "Tạo dự án" }).click();
  await admin.getByRole("link", { name: "Duyệt đơn demo" }).click();
  await admin.getByRole("link", { name: "Thành viên và quyền" }).click();
  await admin.getByLabel("Mã nhân viên hoặc tên").fill("do bui");
  await admin.getByRole("button", { name: "Chọn Đỗ Bùi An" }).click();
  await admin.getByRole("checkbox", { name: "BA" }).check();
  await admin.getByRole("checkbox", { name: "Quản trị dự án" }).check();
  await admin.getByRole("button", { name: "Thêm vào dự án" }).click();
  await expect(admin.getByRole("row", { name: /00123/ })).toContainText("Quản trị dự án");
  await expectAccessible(admin, "thành viên");
  await admin.getByRole("tab", { name: "Quyền của vai trò" }).click();
  await expect(admin.getByRole("table", { name: "Quyền của từng vai trò" })).toBeVisible();
  await expectAccessible(admin, "quyền của vai trò");

  const page = await (await browser.newContext()).newPage();
  await page.goto("/");
  await signIn(page, "00123", temporary);
  await setPassword(page, temporary);
  await expect(page.getByRole("heading", { name: "Dự án" })).toBeVisible();
  await expect(page.getByLabel("Tên dự án mới")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  await expectAccessible(page, "trang dự án");
  await page.getByRole("link", { name: "Duyệt đơn demo" }).click();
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

  await expect(page.getByText("Dự án chưa có kho tri thức trên Git")).toBeVisible();
  const batch = page.url();
  await page.getByRole("link", { name: "Cài kho Git" }).click();
  await page.getByLabel("Máy chủ Git").selectOption({ label: "GitLab thử" });
  await page.getByLabel("Kho (ví dụ nhom/kb-tri-thuc)").fill("nhom/kb");
  await page.getByRole("button", { name: "Lưu kho" }).click();
  await expect(page.getByText("Đã lưu cấu hình Git.")).toBeVisible();

  await page.goto(batch);
  await page.getByRole("link", { name: "Nhập token" }).click();
  await page.getByLabel("Token của bạn").fill("glpat-sai-roi-nhe");
  await page.getByRole("button", { name: "Kiểm và lưu" }).click();
  await expect(page.getByRole("region", { name: "Tài khoản Git" }).getByRole("alert")).toContainText("Token chưa đúng");
  await page.getByLabel("Token của bạn").fill("glpat-e2e-an.do");
  await page.getByRole("button", { name: "Kiểm và lưu" }).click();
  await expect(page.getByText("Đang dùng tài khoản an.do")).toBeVisible();
  await expectAccessible(page, "tài khoản của tôi");
  await page.getByRole("link", { name: "Quay lại việc đang làm" }).click();

  await page.getByRole("button", { name: "Mở MR đề xuất" }).click();
  await page.getByRole("button", { name: "Duyệt và merge" }).click({ timeout: 30_000 });
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("9 mục tri thức");
  await expect(dialog).toContainText("an.do");
  await expectAccessible(page, "xác nhận merge");
  await dialog.getByRole("button", { name: "Merge vào kho" }).click();
  await expect(page.getByText(/Đã merge vào nhom\/kb bởi Đỗ Bùi An/)).toBeVisible();
  await expect(page.getByText("Đã vào kho").first()).toBeVisible();

  await page.getByRole("link", { name: "Duyệt đơn demo" }).click();
  await page.getByRole("checkbox", { name: "Chọn intake.md" }).check();
  await page.getByLabel("Tên lô chuẩn hóa").fill("Lô trùng mã");
  await page.getByRole("button", { name: /Chuẩn hóa 1 file/ }).click();
  await page.getByRole("button", { name: "Mở MR đề xuất" }).click({ timeout: 45_000 });
  await page.getByRole("button", { name: "Rút đề xuất" }).click({ timeout: 30_000 });
  await expectAccessible(page, "xác nhận rút đề xuất");
  await page.getByRole("dialog").getByRole("button", { name: "Rút đề xuất" }).click();
  await page.getByRole("button", { name: "Mở MR đề xuất" }).click();
  await page.getByRole("button", { name: "Duyệt và merge" }).click({ timeout: 30_000 });
  await page.getByRole("dialog").getByRole("button", { name: "Merge vào kho" }).click();
  await expect(page.getByText(/Đã merge vào nhom\/kb/)).toBeVisible();
  await expect(page.locator('[id^="item-RULE-"]').first()).toBeVisible();
});

test("file sai định dạng bị từ chối rõ ràng", async ({ browser }) => {
  const admin = await adminPage(browser);
  const id = await project(admin.request, "Dự án lỗi");
  const { page, id: who } = await person(admin.request, browser, "Bình");
  await join(admin.request, id, who, ["dev"]);
  await page.goto(`/projects/${id}`);
  await page.setInputFiles("#chon-file", { name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ\u0000\u0001") });
  await expect(page.getByRole("region", { name: "Thêm tài liệu" }).getByRole("alert")).toContainText(/không|hỗ trợ|nhị phân/i);
});

for (const width of [320, 375]) {
  test(`các trang nằm gọn ở màn hình ${width}px`, async ({ browser }) => {
    const admin = await adminPage(browser);
    const id = await project(admin.request, "Dự án trên điện thoại");
    await admin.setViewportSize({ width, height: 800 });
    const pages = ["/", `/projects/${id}`, `/projects/${id}/members`, "/account", "/settings/accounts", "/settings/git-servers"];
    for (const path of pages) {
      await admin.goto(path);
      await expect(admin.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(admin.locator(".animate-pulse")).toHaveCount(0);
      expect(await admin.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(width);
      const last = await admin.getByRole("banner").getByRole("button").last().boundingBox();
      expect((last?.x ?? width) + (last?.width ?? 0), `lề phải của menu ở ${path}`).toBeLessThanOrEqual(width - 16);
    }
    for (const name of ["Dự án", "Quản trị"]) {
      const link = admin.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name });
      expect((await link.boundingBox())?.height).toBeLessThanOrEqual(44);
    }
    await expectAccessible(admin, `menu ${width}px`);
  });
}

test("báo rõ đang ở chế độ demo, giao diện tối vẫn đạt trợ năng", async ({ browser }) => {
  const admin = await adminPage(browser);
  await admin.goto("/settings/accounts");
  await expect(admin.getByText("Chế độ demo: kết quả là mẫu ghi sẵn")).toBeVisible();
  await admin.getByRole("button", { name: "Chuyển sang giao diện tối" }).click();
  await expect(admin.locator("html")).toHaveClass(/dark/);
  await admin.waitForTimeout(400);
  await expectAccessible(admin, "tài khoản (tối)");
  await admin.goto("/account");
  await expect(admin.getByRole("heading", { name: "Tài khoản Git" })).toBeVisible();
  await expectAccessible(admin, "tài khoản của tôi (tối)");
});
