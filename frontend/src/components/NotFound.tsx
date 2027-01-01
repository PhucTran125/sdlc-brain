import { SearchX } from "lucide-react";
import Link from "next/link";
import { Empty } from "./ui/Feedback";

export function NotFound({ what }: { what: string }) {
  return (
    <>
      <h1 className="sr-only">Không tìm thấy {what}</h1>
      <Empty icon={SearchX} title={`Không tìm thấy ${what}`}>
        Địa chỉ không đúng, hoặc bạn chưa là thành viên của dự án. Cần xem thì nhờ quản trị dự án thêm mã nhân viên của bạn.{" "}
        <Link href="/" className="font-medium text-primary underline underline-offset-2">Về danh sách dự án</Link>
      </Empty>
    </>
  );
}
