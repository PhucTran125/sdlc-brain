"use client";

import { ExternalLink, GitBranch } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type GitServer, type GitToken, problemText, unwrap } from "@/lib/api";
import { daysLeft, tokenPage } from "@/lib/permissions";
import { safeReturn } from "@/lib/session";
import { dayText } from "@/lib/text";
import { usePolled } from "@/lib/usePolled";
import { Pill } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card, CardHead } from "../ui/Card";
import { Alert, Empty, Notice, Skeleton } from "../ui/Feedback";
import { Field, Input } from "../ui/Field";

const SOON = 14;

async function fetchBoth() {
  const [servers, tokens] = await Promise.all([unwrap(api.GET("/api/git-servers")), unwrap(api.GET("/api/me/git-tokens"))]);
  return { servers, tokens };
}

function Expiry({ date }: { date: string | null }) {
  const left = daysLeft(date);
  if (date === null || left === null) return <Pill>Không rõ ngày hết hạn</Pill>;
  if (left < 0) return <Pill tone="bad">Đã hết hạn {dayText(date)}</Pill>;
  return <Pill tone={left <= SOON ? "warn" : "ok"}>Hết hạn {dayText(date)}{left <= SOON ? `, còn ${left} ngày` : ""}</Pill>;
}

function Guide({ server }: { server: GitServer }) {
  return (
    <div className="text-sm text-muted">
      <a href={tokenPage(server)} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 font-medium text-primary underline underline-offset-2">
        <ExternalLink aria-hidden className="size-4" />
        Mở trang tạo token
      </a>
      {server.kind === "gitlab" ? (
        <p className="mt-1">
          Nên tạo token giới hạn cho đúng kho tri thức (GitLab 19.2 trở lên), chọn: User và Personal Access Token (đọc), Repository (đọc), Branch (đọc, tạo), Commit (tạo), Merge Request (đọc, tạo, merge). GitLab cũ hơn thì chọn quyền <code>api</code>.
        </p>
      ) : (
        <p className="mt-1">Chọn fine-grained token cho đúng kho tri thức, quyền Contents và Pull requests ở mức ghi.</p>
      )}
    </div>
  );
}

function ServerToken({ server, token, onChanged }: { server: GitServer; token: GitToken | undefined; onChanged: () => void }) {
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const path = { params: { path: { server_id: server.id } } };

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    setBusy(true);
    const { error: err } = await api.PUT("/api/me/git-tokens/{server_id}", { ...path, body: { token: value } });
    setBusy(false);
    setValue("");
    if (err) return setError(problemText(err));
    setSaved(true);
    onChanged();
  }

  async function remove() {
    setError(null);
    setSaved(false);
    const { error: err } = await api.DELETE("/api/me/git-tokens/{server_id}", path);
    if (err) return setError(problemText(err));
    onChanged();
  }

  return (
    <li className="space-y-3 border-t border-line pt-4 first:border-0 first:pt-0">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-medium">{server.name}</h3>
        <span className="text-sm text-muted">{server.base_url}</span>
      </div>
      {token ? (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Pill tone="ok">Đang dùng tài khoản {token.username}</Pill>
          <Pill>Token {token.hint}</Pill>
          <Expiry date={token.expires_at} />
          <Button size="sm" variant="ghost" onClick={() => void remove()}>Xóa token</Button>
        </div>
      ) : null}
      <Alert message={error} />
      {saved ? <Notice kind="ok" live>Đã kiểm và lưu token.</Notice> : null}
      <form onSubmit={save} className="flex max-w-xl flex-wrap items-end gap-3">
        <Field id={`token-${server.id}`} label={token ? "Thay bằng token mới" : "Token của bạn"} className="min-w-56 flex-1">
          <Input id={`token-${server.id}`} type="password" required autoComplete="off" value={value} onChange={(e) => setValue(e.target.value)} />
        </Field>
        <Button type="submit" disabled={busy}>{busy ? "Đang kiểm..." : "Kiểm và lưu"}</Button>
      </form>
      <Guide server={server} />
    </li>
  );
}

export function MyTokens() {
  const { data, error, reload } = usePolled(fetchBoth);
  const [back, setBack] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setBack(safeReturn(new URLSearchParams(window.location.search).get("ve"))), 0);
    return () => clearTimeout(timer);
  }, []);

  return (
    <Card aria-labelledby="tai-khoan-git">
      <CardHead
        id="tai-khoan-git"
        title="Tài khoản Git"
        hint="Mở MR và merge chạy bằng token của bạn, nên Git ghi đúng tên bạn. Token được mã hóa, không ai xem lại được."
        action={back && data?.tokens.length ? <Link href={back} className="text-sm font-medium text-primary underline underline-offset-2">Quay lại việc đang làm</Link> : null}
      />
      <Alert message={error} />
      {data === null ? <Skeleton className="h-24" /> : data.servers.length === 0 ? (
        <Empty icon={GitBranch} title="Chưa có máy chủ Git nào">Quản trị hệ thống cần khai máy chủ Git trước, rồi bạn nhập token ở đây.</Empty>
      ) : (
        <ul className="space-y-6">
          {data.servers.map((server) => (
            <ServerToken key={server.id} server={server} token={data.tokens.find((t) => t.server_id === server.id)} onChanged={reload} />
          ))}
        </ul>
      )}
    </Card>
  );
}
