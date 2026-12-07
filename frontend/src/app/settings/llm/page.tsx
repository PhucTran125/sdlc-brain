"use client";

import { Plus, Settings2 } from "lucide-react";
import { useState } from "react";
import { ProfileEditor } from "@/components/llm/ProfileEditor";
import { ProfileList } from "@/components/llm/ProfileList";
import { QualifyCard } from "@/components/llm/QualifyCard";
import { RolesCard } from "@/components/llm/RolesCard";
import { Button } from "@/components/ui/Button";
import { Card, CardHead, PageHead } from "@/components/ui/Card";
import { Alert, Empty, Notice, Skeleton } from "@/components/ui/Feedback";
import { api, type LlmProfile, type LlmSettings, problemText, unwrap } from "@/lib/api";
import { usePolled } from "@/lib/usePolled";

const fetchSettings = () => unwrap(api.GET("/api/llm"));

function Banners({ data }: { data: LlmSettings }) {
  return (
    <>
      {data.demo_mode ? (
        <Notice kind="warn">
          Đang ở <strong>chế độ demo</strong>: phản hồi AI được phát lại từ tệp ghi sẵn, cấu hình dưới đây chưa được dùng. Xóa <code>KB_DEMO_REPLAY</code> rồi khởi động lại để dùng AI thật.
        </Notice>
      ) : null}
      {data.is_admin ? null : <Notice kind="info">Bạn chỉ xem được. Chỉ quản trị viên (KB_ADMINS) mới đổi được cấu hình AI.</Notice>}
    </>
  );
}

type BodyProps = { data: LlmSettings; reload: () => void; onEdit: (profile: LlmProfile | null) => void; onImport: () => void };

function FileSource({ data, onImport }: { data: LlmSettings; onImport: () => void }) {
  return (
    <Card>
      <CardHead title="Đang dùng cấu hình từ tệp" hint="Cấu hình hiện lấy từ config/llm.yaml trên máy chủ. Nhập vào ứng dụng để sửa trên giao diện." />
      <Button disabled={!data.is_admin} onClick={onImport}>Nhập vào ứng dụng để chỉnh sửa</Button>
    </Card>
  );
}

function Managed({ data, reload, onEdit }: Omit<BodyProps, "onImport">) {
  const roles = { extractor: data.extractor, guard_llm: data.guard_llm, light: data.light };
  return (
    <>
      <RolesCard key={`${data.extractor}|${data.guard_llm}|${data.light}|${data.local_only}`} settings={data} onSaved={reload} />
      <section aria-labelledby="ds-profile" className="space-y-3">
        <div className="flex items-center justify-between gap-3">
          <h2 id="ds-profile" className="text-base font-semibold">Profile ({data.profiles.length})</h2>
          {data.is_admin ? (
            <Button onClick={() => onEdit(null)}>
              <Plus aria-hidden className="size-4" />
              Thêm profile
            </Button>
          ) : null}
        </div>
        {data.profiles.length === 0 ? (
          <Empty icon={Settings2} title="Chưa có profile nào">Thêm profile đầu tiên, ví dụ Claude hoặc Ollama.</Empty>
        ) : (
          <ProfileList profiles={data.profiles} roles={roles} canEdit={data.is_admin} onEdit={onEdit} onChanged={reload} />
        )}
      </section>
      <QualifyCard settings={data} onChanged={reload} />
    </>
  );
}

export default function LlmSettingsPage() {
  const { data, error: loadError, reload } = usePolled(fetchSettings, 4000);
  const [editor, setEditor] = useState<{ profile: LlmProfile | null } | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function importFile() {
    setError(null);
    const { error: err } = await api.POST("/api/llm/import");
    if (err) return setError(problemText(err));
    reload();
  }

  const head = (
    <PageHead
      title="Cài đặt AI"
      hint="Chọn model cho từng vai trò. Mỗi người dùng tự cấu hình AI của mình: Claude, Ollama, vLLM hoặc dịch vụ tương thích OpenAI."
    />
  );
  if (data === null) {
    return (
      <>
        {head}
        <Alert message={loadError} />
        <Skeleton className="h-48" />
      </>
    );
  }

  return (
    <div className="space-y-6">
      {head}
      <Alert message={error ?? loadError} />
      <Banners data={data} />
      {data.source === "file" ? (
        <FileSource data={data} onImport={() => void importFile()} />
      ) : (
        <Managed data={data} reload={reload} onEdit={(profile) => setEditor({ profile })} />
      )}
      {editor ? (
        <ProfileEditor
          key={editor.profile?.name ?? "moi"}
          open
          editing={editor.profile}
          settings={data}
          onClose={() => setEditor(null)}
          onSaved={() => { setEditor(null); reload(); }}
        />
      ) : null}
    </div>
  );
}
