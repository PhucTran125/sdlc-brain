"use client";

import { Plus, Settings2 } from "lucide-react";
import { useCallback, useState } from "react";
import { useConnection } from "@/components/llm/Connection";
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

function FileSource({ data, onAdd, onImport }: { data: LlmSettings; onAdd: () => void; onImport: () => void }) {
  return (
    <Card>
      <CardHead
        title="Chưa có AI nào của bạn"
        hint={`Đang dùng cấu hình mặc định từ tệp (extractor: ${data.extractor ?? "chưa có"}, guard: ${data.guard_llm ?? "chưa có"}).`}
      />
      <div className="flex flex-wrap gap-3">
        <Button disabled={!data.is_admin} onClick={onAdd}>
          <Plus aria-hidden className="size-4" />
          Thêm AI của tôi
        </Button>
        <Button variant="secondary" disabled={!data.is_admin} onClick={onImport}>Nhập các profile mẫu để chỉnh sửa</Button>
      </div>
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
          <h2 id="ds-profile" className="text-base font-semibold">AI đã thêm ({data.profiles.length})</h2>
          {data.is_admin ? (
            <Button onClick={() => onEdit(null)}>
              <Plus aria-hidden className="size-4" />
              Thêm AI
            </Button>
          ) : null}
        </div>
        {data.profiles.length === 0 ? (
          <Empty icon={Settings2} title="Chưa có AI nào">Bấm “Thêm AI” và chọn Claude, OpenAI, Ollama hoặc LM Studio.</Empty>
        ) : (
          <ProfileList profiles={data.profiles} roles={roles} canEdit={data.is_admin} onEdit={onEdit} onChanged={reload} />
        )}
      </section>
      <QualifyCard settings={data} onChanged={reload} />
    </>
  );
}

export default function LlmSettingsPage() {
  const { connect, refresh } = useConnection();
  const { data, error: loadError, reload: reloadSettings } = usePolled(fetchSettings, 4000);
  const reload = useCallback(() => {
    reloadSettings();
    refresh();
  }, [reloadSettings, refresh]);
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
      hint="Dùng được AI trả phí (Claude, OpenAI/Codex) hoặc AI chạy trên máy (Ollama, LM Studio, vLLM). Chọn nguồn, nhập tên model, bấm Lưu và kết nối."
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
        <FileSource data={data} onAdd={() => setEditor({ profile: null })} onImport={() => void importFile()} />
      ) : (
        <Managed data={data} reload={reload} onEdit={(profile) => setEditor({ profile })} />
      )}
      {editor ? (
        <ProfileEditor
          key={editor.profile?.name ?? "moi"}
          editing={editor.profile}
          settings={data}
          onClose={() => setEditor(null)}
          onSaved={(name) => { setEditor(null); reload(); void connect(name).then(reload); }}
        />
      ) : null}
    </div>
  );
}
