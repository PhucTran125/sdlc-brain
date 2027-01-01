"use client";

import { PageHead } from "@/components/ui/Card";
import { ServerList } from "@/components/git/ServerList";

export default function GitServersPage() {
  return (
    <>
      <PageHead title="Máy chủ Git" hint="Quản trị dự án chỉ chọn được kho trên các máy chủ trong danh sách này." />
      <ServerList />
    </>
  );
}
