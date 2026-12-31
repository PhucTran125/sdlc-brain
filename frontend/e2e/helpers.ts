import AxeBuilder from "@axe-core/playwright";
import { expect, type APIRequestContext, type Browser, type Page } from "@playwright/test";
import { fileURLToPath } from "node:url";

export const intake = fileURLToPath(new URL("../../samples/synthetic/intake.md", import.meta.url));
export const ADMIN_STATE = fileURLToPath(new URL("./.auth/admin.json", import.meta.url));
export const ADMIN_FILE = fileURLToPath(new URL("./.auth/admin.txt", import.meta.url));
export const PASSWORD = "con meo treo cay cau";
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

export async function expectAccessible(page: Page, label: string) {
  const result = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const summary = result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
  expect(summary, `Vi phạm trợ năng ở ${label}`).toEqual([]);
}

export async function signIn(page: Page, code: string, password: string) {
  await page.getByLabel("Mã nhân viên").fill(code);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
}

export async function setPassword(page: Page, temporary: string) {
  await page.getByLabel("Mật khẩu tạm").fill(temporary);
  await page.getByLabel("Mật khẩu mới", { exact: true }).fill(PASSWORD);
  await page.getByLabel("Nhập lại mật khẩu mới").fill(PASSWORD);
  await page.getByRole("button", { name: "Đổi mật khẩu" }).click();
}

export async function adminPage(browser: Browser): Promise<Page> {
  return (await browser.newContext({ storageState: ADMIN_STATE })).newPage();
}

let made = 0;

export async function person(admin: APIRequestContext, browser: Browser, name: string) {
  made += 1;
  const code = `e${Date.now()}${made}`;
  const reply = await admin.post("/api/accounts", { data: { code, name } });
  const { account, temporary_password } = (await reply.json()) as { account: { id: number }; temporary_password: string };
  const page = await (await browser.newContext()).newPage();
  await page.request.post("/api/auth/login", { data: { code, password: temporary_password } });
  const changed = await page.request.post("/api/auth/password", { data: { current: temporary_password, new: PASSWORD } });
  expect(changed.status()).toBe(204);
  return { id: account.id, code, name, page };
}

export async function project(admin: APIRequestContext, name: string): Promise<number> {
  const reply = await admin.post("/api/projects", { data: { name } });
  return ((await reply.json()) as { id: number }).id;
}

export async function join(admin: APIRequestContext, projectId: number, accountId: number, roles: string[]) {
  const reply = await admin.put(`/api/projects/${projectId}/members/${accountId}`, { data: { roles } });
  expect(reply.status()).toBe(200);
}
