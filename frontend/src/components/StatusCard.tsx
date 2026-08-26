export function StatusCard({
  label,
  value,
  detail,
  ok,
}: {
  label: string;
  value: string;
  detail?: string;
  ok: boolean;
}) {
  return (
    <div className="rounded-xl border border-black/10 p-5 dark:border-white/15">
      <div className="flex items-center gap-2">
        <span
          aria-hidden
          className={`size-2 rounded-full ${ok ? "bg-emerald-500" : "bg-red-500"}`}
        />
        <span className="text-xs font-medium tracking-wide uppercase opacity-60">{label}</span>
      </div>
      <p className="mt-2 font-mono text-lg">{value}</p>
      {detail ? <p className="mt-1 text-sm opacity-60">{detail}</p> : null}
    </div>
  );
}
