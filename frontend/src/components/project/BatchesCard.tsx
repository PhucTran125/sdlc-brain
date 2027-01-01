import { Layers } from "lucide-react";
import Link from "next/link";
import type { Submission } from "@/lib/api";
import { dateText, money } from "@/lib/text";
import { StatusBadge, VerdictBadge } from "../Badge";
import { Card, CardHead } from "../ui/Card";
import { Empty } from "../ui/Feedback";
import { Table, Td, Th } from "../ui/Table";

function SubmissionTable({ subs }: { subs: Submission[] }) {
  return (
    <Table caption="Danh sách lô">
      <thead>
        <tr><Th>Lô</Th><Th>Trạng thái</Th><Th>Kết luận guard</Th><Th>Vòng</Th><Th>Người tạo</Th><Th>Chi phí</Th><Th>Tạo lúc</Th></tr>
      </thead>
      <tbody>
        {subs.map((s) => (
          <tr key={s.id}>
            <Td><Link className="font-medium text-primary underline-offset-2 hover:underline" href={`/submissions/${s.id}`}>{s.title}</Link></Td>
            <Td><StatusBadge status={s.status} /></Td>
            <Td><VerdictBadge verdict={s.verdict} /></Td>
            <Td>{s.round}</Td>
            <Td>{s.created_by_name}</Td>
            <Td>{money(s.cost_usd)}</Td>
            <Td className="text-muted">{dateText(s.created_at)}</Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

export function BatchesCard({ subs }: { subs: Submission[] }) {
  return (
    <Card aria-labelledby="ds-lo">
      <CardHead id="ds-lo" title="Các lô chuẩn hóa" />
      {subs.length === 0 ? <Empty icon={Layers} title="Chưa có lô nào" /> : <SubmissionTable subs={subs} />}
    </Card>
  );
}
