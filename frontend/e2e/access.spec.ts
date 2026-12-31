import { expect, test } from "@playwright/test";
import { adminPage, expectAccessible, intake, join, PASSWORD, person, project, signIn } from "./helpers";

test("mỗi người chỉ thấy và làm đúng phần của mình", async ({ browser }) => {
  test.setTimeout(120_000);
  const admin = await adminPage(browser);
  const id = await project(admin.request, "Dự án kín");
  const ba = await person(admin.request, browser, "Lan BA");
  const other = await person(admin.request, browser, "Minh");
  await join(admin.request, id, ba.id, ["ba"]);

  await ba.page.goto(`/projects/${id}`);
  await ba.page.setInputFiles("#chon-file", intake);
  await expect(ba.page.getByRole("cell", { name: "Đã đọc" })).toBeVisible();
  await ba.page.getByLabel("Tên lô chuẩn hóa").fill("Lô kín");
  await ba.page.getByRole("button", { name: /Chuẩn hóa 1 file/ }).click();
  await expect(ba.page.getByText("Đạt, có cảnh báo").first()).toBeVisible({ timeout: 45_000 });
  const batch = ba.page.url();

  await other.page.goto("/");
  await expect(other.page.getByText("Bạn chưa được thêm vào dự án nào")).toBeVisible();
  for (const [path, what] of [[`/projects/${id}`, "dự án"], [`/projects/${id}/members`, "dự án"], [batch, "lô"]] as const) {
    await other.page.goto(path);
    await expect(other.page.getByText(`Không tìm thấy ${what}`).first()).toBeVisible();
    await expect(other.page.getByText("Dự án kín")).toHaveCount(0);
  }
  await expectAccessible(other.page, "không tìm thấy");
  await other.page.goto("/settings/accounts");
  await expect(other.page.getByText("Bạn không có quyền vào trang này")).toBeVisible();

  await join(admin.request, id, other.id, ["viewer"]);
  await other.page.goto(`/projects/${id}`);
  await expect(other.page.getByRole("heading", { level: 1, name: "Dự án kín" })).toBeVisible();
  await expect(other.page.getByText("Bạn đang xem dự án này.")).toBeVisible();
  await expect(other.page.locator("#chon-file")).toHaveCount(0);
  await expect(other.page.getByRole("button", { name: /Chuẩn hóa/ })).toHaveCount(0);
  await other.page.goto(batch);
  await expect(other.page.getByText("chờ người có quyền mở MR đề xuất")).toBeVisible();
  await expect(other.page.getByRole("button", { name: "Mở MR đề xuất" })).toHaveCount(0);

  await admin.request.delete(`/api/projects/${id}/members/${other.id}`);
  await expect(other.page.getByText("Không tìm thấy lô").first()).toBeVisible({ timeout: 10_000 });

  await ba.page.goto(`/projects/${id}`);
  await ba.page.getByLabel("Nội dung").fill("Đang gõ dở một ghi chú dài");
  await ba.page.request.post("/api/auth/logout");
  await expect(ba.page.getByText("Phiên làm việc đã kết thúc")).toBeVisible({ timeout: 10_000 });
  await signIn(ba.page, ba.code, PASSWORD);
  await expect(ba.page.getByLabel("Nội dung")).toHaveValue("Đang gõ dở một ghi chú dài");

  await admin.goto("/settings/accounts");
  await admin.getByLabel("Tìm theo mã hoặc tên").fill("lan ba");
  await admin.getByRole("button", { name: `Khóa ${ba.code}` }).click();
  await admin.getByRole("dialog").getByRole("button", { name: "Khóa tài khoản" }).click();
  await expect(admin.getByRole("row", { name: new RegExp(ba.code) })).toContainText("Đã khóa");
  await expect(ba.page.getByText("Phiên làm việc đã kết thúc")).toBeVisible({ timeout: 10_000 });
});
