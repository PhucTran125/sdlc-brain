"use client";

import clsx from "clsx";
import { Cloud, HardDrive } from "lucide-react";
import { SOURCES, type SourceId } from "@/lib/llmPresets";

type Props = { value: SourceId; onChange: (id: SourceId) => void };

export function SourcePicker({ value, onChange }: Props) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">Bạn dùng AI nào?</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {SOURCES.map((s) => {
          const Icon = s.tag === "Trả phí" ? Cloud : HardDrive;
          const on = value === s.id;
          return (
            <label
              key={s.id}
              className={clsx(
                "flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm focus-within:ring-2 focus-within:ring-[var(--ring)]",
                on ? "border-primary bg-info-bg" : "border-line hover:bg-surface-2",
              )}
            >
              <input type="radio" name="source" value={s.id} checked={on} onChange={() => onChange(s.id)} className="sr-only" />
              <Icon aria-hidden className="mt-0.5 size-4 shrink-0" />
              <span>
                <span className="block font-medium">{s.label}</span>
                <span className={clsx("block text-xs", on ? "text-info-fg" : "text-muted")}>{s.tag} · {s.hint}</span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
