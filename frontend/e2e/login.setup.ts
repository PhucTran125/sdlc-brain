import { expect, test as setup } from "@playwright/test";
import { readFileSync } from "node:fs";
import { ADMIN_FILE, ADMIN_STATE, expectAccessible, setPassword, signIn } from "./helpers";

setup("quản trị đầu tiên đăng nhập bằng mật khẩu tạm rồi đặt mật khẩu mới", async ({ page }) => {
  const temporary = /Mật khẩu tạm: (\S+)/.exec(readFileSync(ADMIN_FILE, "utf-8"))?.[1] ?? "";
  await page.goto("/");
  await expectAccessible(page, "đăng nhập");
  await signIn(page, "qt01", "sai mat khau");
  await expect(page.locator("form").getByRole("alert")).toContainText("chưa đúng");
  await expect(page.getByLabel("Mã nhân viên")).toHaveValue("qt01");

  await signIn(page, "QT01", temporary);
  await expect(page.getByRole("heading", { name: "Đặt mật khẩu của bạn" })).toBeVisible();
  await expectAccessible(page, "đặt mật khẩu lần đầu");
  await setPassword(page, temporary);
  await expect(page.getByRole("heading", { name: "Dự án" })).toBeVisible();
  await page.context().storageState({ path: ADMIN_STATE });
});
