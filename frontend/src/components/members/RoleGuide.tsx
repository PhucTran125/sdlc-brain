import { Check } from "lucide-react";
import type { RoleGuide as Guide } from "@/lib/api";
import { Table, Td, Th } from "../ui/Table";

function Mark({ on }: { on: boolean }) {
  return on ? (
    <span className="inline-flex text-ok-fg"><Check aria-hidden className="size-4" /><span className="sr-only">Có</span></span>
  ) : <span className="sr-only">Không</span>;
}

export function RoleGuide({ guide }: { guide: Guide }) {
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">Bảng này là quy định chung của hệ thống, chỉ để xem. Có nhiều vai trò thì được cộng quyền.</p>
      <Table caption="Quyền của từng vai trò" className="min-w-[60rem]">
        <thead>
          <tr>
            <Th>Việc</Th>
            {guide.roles.map((role) => <Th key={role.key}>{role.name}</Th>)}
            <Th>Quản trị hệ thống</Th>
          </tr>
        </thead>
        <tbody>
          {guide.permissions.map((permission) => (
            <tr key={permission.key}>
              <Td className="min-w-56">{permission.name}</Td>
              {guide.roles.map((role) => <Td key={role.key}><Mark on={role.permissions.includes(permission.key)} /></Td>)}
              <Td><Mark on={guide.system_admin.includes(permission.key)} /></Td>
            </tr>
          ))}
          <tr>
            <Td>Tạo dự án, quản lý tài khoản, máy chủ Git</Td>
            {guide.roles.map((role) => <Td key={role.key}><Mark on={false} /></Td>)}
            <Td><Mark on /></Td>
          </tr>
        </tbody>
      </Table>
    </div>
  );
}
