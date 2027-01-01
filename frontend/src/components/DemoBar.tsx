"use client";

import { FlaskConical } from "lucide-react";
import { useMe } from "./AuthGate";

export function DemoBar() {
  const me = useMe();
  if (me?.ai_mode !== "demo") return null;
  return (
    <div role="status" className="border-b border-line bg-warn-bg text-warn-fg">
      <p className="mx-auto flex max-w-[1440px] items-center gap-3 px-4 py-2 text-sm font-medium sm:px-6">
        <FlaskConical aria-hidden className="size-4 shrink-0" />
        Chế độ demo: kết quả là mẫu ghi sẵn, không phải từ tài liệu của bạn.
      </p>
    </div>
  );
}
