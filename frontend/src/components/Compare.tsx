"use client";

import { Fragment, useEffect, useRef } from "react";
import type { Compare, Draft } from "@/lib/api";
import { itemsCiting, splitSegmentTags, TYPE_LABEL } from "@/lib/text";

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
      {splitSegmentTags(line).map((piece, n) =>
        piece.kind === "text" ? (
          <Fragment key={n}>{piece.text}</Fragment>
        ) : (
          <button key={n} type="button" className="tag" onClick={() => onSegment(piece.id)} aria-label={`Xem đoạn nguồn ${piece.id}`}>
            {piece.id}
          </button>
        ),
      )}
    </>
  );
}

function ItemBody({ draft, onSegment }: { draft: Draft; onSegment: (id: string) => void }) {
  const lines = draft.body_md.split("\n").filter((l) => l.trim() !== "");
  return (
    <>
      {lines.map((line, n) =>
        line.startsWith("#") ? (
          <h4 key={n}>{line.replace(/^#+\s*/, "")}</h4>
        ) : (
          <p key={n} style={{ margin: "2px 0" }}>
            <Line line={line.replace(/^-\s*/, "• ")} onSegment={onSegment} />
          </p>
        ),
      )}
    </>
  );
}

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
    <div className="compare">
      <section aria-label="Tài liệu gốc">
        <h2>Tài liệu gốc</h2>
        <div className="pane" tabIndex={0} role="region" aria-label="Các đoạn của tài liệu gốc">
          {data.raws.map(({ raw, segments }) => (
            <div key={raw.id}>
              <h3>{raw.filename} <span className="muted">(hạng {raw.source_rank})</span></h3>
              {segments.map((s) => {
                const on = segment === s.id || itemSources.has(s.id);
                return (
                  <button
                    key={s.id}
                    type="button"
                    id={`seg-${s.id}`}
                    ref={(el) => { if (el) segmentRefs.current.set(s.id, el); }}
                    className={`seg${on ? " on" : ""}`}
                    aria-pressed={on}
                    onClick={() => { onSegment(segment === s.id ? null : s.id); onItem(null); }}
                  >
                    <code>{s.id}</code>{s.text}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </section>
      <section aria-label="Bản chuẩn hóa">
        <h2>Bản chuẩn hóa</h2>
        <div className="pane" tabIndex={0} role="region" aria-label="Các mục tri thức đã chuẩn hóa">
          {data.items.map((d) => {
            const on = item === d.kb_id || cited.has(d.kb_id);
            return (
              <article
                key={d.kb_id}
                id={`item-${d.kb_id}`}
                ref={(el) => { if (el) itemRefs.current.set(d.kb_id, el); }}
                className={`item${on ? " on" : ""}`}
              >
                <h3>
                  <button type="button" className="secondary" aria-pressed={item === d.kb_id} onClick={() => { onItem(item === d.kb_id ? null : d.kb_id); onSegment(null); }}>
                    {d.kb_id}
                  </button>{" "}
                  {TYPE_LABEL[d.type] ?? d.type}: {d.title}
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
