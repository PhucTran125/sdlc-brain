"use client";

import clsx from "clsx";
import type { ReactNode } from "react";

type Tab<K extends string> = { key: K; label: ReactNode };
type Props<K extends string> = { tabs: Tab<K>[]; value: K; onChange: (key: K) => void; label: string };

export function Tabs<K extends string>({ tabs, value, onChange, label }: Props<K>) {
  return (
    <div role="tablist" aria-label={label} className="mb-4 flex gap-1 border-b border-line">
      {tabs.map((tab) => (
        <button
          key={tab.key}
          role="tab"
          type="button"
          id={`tab-${tab.key}`}
          aria-selected={value === tab.key}
          aria-controls={`panel-${tab.key}`}
          onClick={() => onChange(tab.key)}
          className={clsx(
            "-mb-px min-h-10 cursor-pointer border-b-2 px-4 text-sm font-medium transition-colors",
            value === tab.key ? "border-primary text-primary" : "border-transparent text-muted hover:text-fg",
          )}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
