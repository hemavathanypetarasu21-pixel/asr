export default function MetricTile({
  label,
  value,
  hint,
  tone = "default",
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "warn";
}) {
  return (
    <div className={`rounded-xl border p-4 ${tone === "warn" ? "border-danger/40 bg-danger-soft" : "border-line bg-subtle"}`}>
      <p className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-lg font-semibold text-heading">{value}</p>
      {hint && <p className={`mt-0.5 text-sm ${tone === "warn" ? "text-danger" : "text-muted"}`}>{hint}</p>}
    </div>
  );
}
