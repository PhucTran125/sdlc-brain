"use client";

import { Files } from "lucide-react";
import { useState } from "react";
import type { Project, RawItem } from "@/lib/api";
import { can, reasonFor } from "@/lib/permissions";
import { Pill } from "../ui/Badge";
import { Card, CardHead } from "../ui/Card";
import { Empty, Notice } from "../ui/Feedback";
import { Table, Td, Th } from "../ui/Table";
import { Upload } from "../Upload";
import { BatchForm } from "./BatchForm";

type RawProps = { raws: RawItem[]; picked: Set<number>; onToggle: ((id: number) => void) | null };

function RawTable({ raws, picked, onToggle }: RawProps) {
  return (
    <Table caption="Danh sách file thô">
      <thead>
        <tr>{onToggle ? <Th>Chọn</Th> : null}<Th>Tên file</Th><Th>Loại</Th><Th>Hạng nguồn</Th><Th>Đọc</Th></tr>
      </thead>
      <tbody>
        {raws.map((r) => (
          <tr key={r.id}>
            {onToggle ? (
              <Td>
                <input
                  type="checkbox"
                  aria-label={`Chọn ${r.filename}`}
                  checked={picked.has(r.id)}
                  disabled={r.parse_status !== "ok"}
                  onChange={() => onToggle(r.id)}
                  className="size-4 cursor-pointer accent-[var(--primary)]"
                />
              </Td>
            ) : null}
            <Td className="font-medium">{r.filename}</Td>
            <Td><Pill>{r.kind}</Pill></Td>
            <Td>{r.source_rank}</Td>
            <Td>
              {r.parse_status === "ok" ? <Pill tone="ok">Đã đọc</Pill> : <Pill tone="bad">Không đọc được: {r.parse_error ?? ""}</Pill>}
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

type Props = { project: Project; raws: RawItem[]; onChanged: () => void };

function ReadOnlyFiles({ raws }: { raws: RawItem[] }) {
  return (
    <>
      <Notice kind="info">Bạn đang xem dự án này. {reasonFor("kb.propose")}</Notice>
      <Card aria-labelledby="ds-file">
        <CardHead id="ds-file" title="File đã tải lên" />
        {raws.length === 0 ? <Empty icon={Files} title="Chưa có file nào" /> : <RawTable raws={raws} picked={new Set()} onToggle={null} />}
      </Card>
    </>
  );
}

function WorkingFiles({ project, raws, onChanged }: Props) {
  const [picked, setPicked] = useState<Set<number>>(new Set());

  function toggle(id: number) {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  }

  function uploaded(items: RawItem[]) {
    setPicked(new Set([...picked, ...items.filter((i) => i.parse_status === "ok").map((i) => i.id)]));
    onChanged();
  }

  return (
    <>
      <Upload projectId={project.id} onDone={uploaded} />
      <Card aria-labelledby="ds-file">
        <CardHead id="ds-file" title="File đã tải lên" hint="Tick các file đưa vào một lô chuẩn hóa." />
        {raws.length === 0 ? (
          <Empty icon={Files} title="Chưa có file nào">Kéo thả file vào khung phía trên để bắt đầu.</Empty>
        ) : <RawTable raws={raws} picked={picked} onToggle={toggle} />}
        <BatchForm projectId={project.id} picked={Array.from(picked)} />
      </Card>
    </>
  );
}

export function FilesCard(props: Props) {
  return can(props.project, "kb.propose") ? <WorkingFiles {...props} /> : <ReadOnlyFiles raws={props.raws} />;
}
