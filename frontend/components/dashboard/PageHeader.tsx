import type { ReactNode } from "react";

export default function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  compact = false,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  actions?: ReactNode;
  compact?: boolean;
}) {
  return (
    <>
      <header className={`sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-line bg-surface/85 pl-16 pr-4 backdrop-blur-md md:px-8 lg:px-10 ${compact ? "lg:h-12 lg:shrink-0" : ""}`}>
        <h1 className="truncate text-lg font-semibold tracking-tight text-heading">{title}</h1>
        {actions}
      </header>
      <div className={`mx-auto w-full max-w-7xl px-4 pt-8 sm:px-6 lg:px-10 ${compact ? "lg:shrink-0 lg:pt-3" : ""}`}>
        <p className="eyebrow">{eyebrow}</p>
        {description && <p className={`mt-2 max-w-3xl text-[15px] leading-7 text-muted ${compact ? "lg:mt-1 lg:text-xs lg:leading-4" : ""}`}>{description}</p>}
      </div>
    </>
  );
}
