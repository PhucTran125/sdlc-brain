"use client";

import clsx from "clsx";
import { Fragment, useEffect, useRef } from "react";
import type { Compare, Draft } from "@/lib/api";
import { bodyLines, itemsCiting, splitInline, TYPE_LABEL } from "@/lib/text";
import { Pill } from "./ui/Badge";

type Props = {
  data: Compare;
  segment: string | null;
  item: string | null;
  onSegment: (id: string | null) => void;
  onItem: (id: string | null) => void;
};

function Line({ line, onSegment }: { line: string; onSegment: (id: string) => void }) {
  return (
    <>
      {splitInline(line).map((piece, n) =>
        piece.kind === "text" ? (
          <Fragment key={n}>{piece.text}</Fragment>
        ) : piece.kind === "strong" ? (
          <strong key={n} className="font-semibold">{piece.text}</strong>
        ) : (
          <button
            key={n}
            type="button"
            onClick={() => onSegment(piece.id)}
            aria-label={`Xem đoạn nguồn ${piece.id}`}
            className="mx-0.5 inline-flex min-h-6 min-w-6 cursor-pointer items-center rounded-md bg-info-bg px-1.5 font-mono text-xs font-semibold text-info-fg hover:opacity-80"
          >
            {piece.id}
          </button>
        ),
      )}
    </>
  );
}

function ItemBody({ draft, onSegment }: { draft: Draft; onSegment: (id: string) => void }) {
  const lines = bodyLines(draft.body_md, draft.title);
  return (
    <div className="space-y-1 text-sm">
      {lines.map((line, n) =>
        line.startsWith("#") ? (
          <h4 key={n} className="pt-1 text-xs font-semibold uppercase tracking-wide text-muted">{line.replace(/^#+\s*/, "")}</h4>
        ) : (
          <p key={n}><Line line={line.replace(/^-\s*/, "• ")} onSegment={onSegment} /></p>
        ),
      )}
    </div>
  );
}

const PANE = "h-[68vh] overflow-y-auto rounded-xl border border-line bg-surface p-3";

export function CompareView({ data, segment, item, onSegment, onItem }: Props) {
  const segmentRefs = useRef(new Map<string, HTMLElement>());
  const itemRefs = useRef(new Map<string, HTMLElement>());
  const cited = segment ? new Set(itemsCiting(data.items, segment)) : new Set<string>();
  const itemSources = new Set(data.items.find((d) => d.kb_id === item)?.sources.map((s) => s.segment_id) ?? []);

  useEffect(() => {
    if (segment) segmentRefs.current.get(segment)?.scrollIntoView({ block: "nearest" });
  }, [segment]);
  useEffect(() => {
    if (item) itemRefs.current.get(item)?.scrollIntoView({ block: "nearest" });
  }, [item]);

  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <section aria-label="Tài liệu gốc">
        <h2 className="mb-2 text-sm font-semibold">Tài liệu gốc</h2>
        <div className={PANE} tabIndex={0} role="region" aria-label="Các đoạn của tài liệu gốc">
          {data.raws.map(({ raw, segments }) => (
            <div key={raw.id} className="mb-4">
              <h3 className="sticky top-0 mb-1 flex items-center gap-2 bg-surface py-1 text-sm font-semibold">
                {raw.filename} <Pill>hạng {raw.source_rank}</Pill>
              </h3>
              {segments.map((s) => {
                const on = segment === s.id || itemSources.has(s.id);
                return (
                  <button
                    key={s.id}
                    type="button"
                    id={`seg-${s.id}`}
                    data-seg
                    data-on={on || undefined}
                    ref={(el) => { if (el) segmentRefs.current.set(s.id, el); }}
                    aria-pressed={on}
                    onClick={() => { onSegment(segment === s.id ? null : s.id); onItem(null); }}
                    className={clsx(
                      "my-0.5 block w-full cursor-pointer rounded-md border px-2 py-1 text-left text-sm",
                      on ? "border-mark-line bg-mark" : "border-transparent hover:bg-surface-2",
                    )}
                  >
                    <code className="mr-2 text-xs text-muted">{s.id}</code>{s.text}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </section>
      <section aria-label="Bản chuẩn hóa">
        <h2 className="mb-2 text-sm font-semibold">Bản chuẩn hóa</h2>
        <div className={PANE} tabIndex={0} role="region" aria-label="Các mục tri thức đã chuẩn hóa">
          {data.items.map((d) => {
            const on = item === d.kb_id || cited.has(d.kb_id);
            return (
              <article
                key={d.kb_id}
                id={`item-${d.kb_id}`}
                data-item
                data-on={on || undefined}
                ref={(el) => { if (el) itemRefs.current.set(d.kb_id, el); }}
                className={clsx("my-2 rounded-lg border p-3", on ? "border-mark-line bg-mark" : "border-line")}
              >
                <h3 className="mb-1 flex flex-wrap items-center gap-2 text-sm font-semibold">
                  <button
                    type="button"
                    data-item-pick
                    aria-pressed={item === d.kb_id}
                    onClick={() => { onItem(item === d.kb_id ? null : d.kb_id); onSegment(null); }}
                    className="min-h-6 cursor-pointer rounded-md border border-line bg-surface px-2 font-mono text-xs hover:bg-surface-2"
                  >
                    {d.kb_id}
                  </button>
                  <Pill tone="info">{TYPE_LABEL[d.type] ?? d.type}</Pill>
                  {d.title}
                </h3>
                <ItemBody draft={d} onSegment={(id) => { onSegment(id); onItem(null); }} />
              </article>
            );
          })}
        </div>
      </section>
    </div>
  );
}
