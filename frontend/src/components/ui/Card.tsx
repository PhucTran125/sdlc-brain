import clsx from "clsx";
import type { HTMLAttributes, ReactNode } from "react";

export function Card({ className, ...rest }: HTMLAttributes<HTMLElement>) {
  return <section className={clsx("rounded-xl border border-line bg-surface p-5 shadow-sm", className)} {...rest} />;
}

type HeadProps = { title: string; id?: string; hint?: ReactNode; action?: ReactNode };

export function CardHead({ title, id, hint, action }: HeadProps) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 id={id} className="text-base font-semibold">{title}</h2>
        {hint ? <p className="mt-0.5 text-sm text-muted">{hint}</p> : null}
      </div>
      {action}
    </div>
  );
}

type PageHeadProps = { title: string; eyebrow?: ReactNode; hint?: ReactNode; action?: ReactNode };

export function PageHead({ title, eyebrow, hint, action }: PageHeadProps) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        {eyebrow ? <p className="mb-1 text-sm font-medium text-muted">{eyebrow}</p> : null}
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {hint ? <p className="mt-1 text-sm text-muted">{hint}</p> : null}
      </div>
      {action}
    </div>
  );
}
