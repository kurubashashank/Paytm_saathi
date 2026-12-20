export function RiskBadge({ level }: { level: string }) {
  const styles: Record<string, string> = {
    HIGH_PRIORITY: "bg-red-50 text-red-700 border-red-200",
    REQUIRES_ATTENTION: "bg-amber-50 text-amber-800 border-amber-200",
    INFORMATIONAL: "bg-sky-50 text-sky-700 border-sky-200",
    NORMAL: "bg-emerald-50 text-emerald-700 border-emerald-200",
  };
  const labels: Record<string, string> = {
    HIGH_PRIORITY: "High Priority",
    REQUIRES_ATTENTION: "Needs Review",
    INFORMATIONAL: "Info",
    NORMAL: "Normal",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${styles[level] || styles.NORMAL}`}>
      {labels[level] || level}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    SUCCESS: "bg-emerald-50 text-emerald-700",
    PENDING: "bg-amber-50 text-amber-700",
    FAILED: "bg-slate-100 text-slate-700",
    REVERSED: "bg-indigo-50 text-indigo-700",
    UNKNOWN: "bg-slate-100 text-slate-600",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${styles[status] || styles.UNKNOWN}`}>
      {status}
    </span>
  );
}

export function SourceBadge({ level }: { level: string }) {
  const labels: Record<string, { text: string; cls: string }> = {
    SIMULATED: { text: "Simulated", cls: "bg-blue-50 text-blue-700 border-blue-200" },
    USER_PROVIDED: { text: "User Uploaded", cls: "bg-teal-50 text-teal-700 border-teal-200" },
    PARSED: { text: "Parsed", cls: "bg-slate-50 text-slate-700 border-slate-200" },
    PROVIDER_CONFIRMED: { text: "Provider Confirmed", cls: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  };
  const item = labels[level] || { text: level, cls: "bg-slate-50 text-slate-600 border-slate-200" };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium ${item.cls}`}>
      {item.text}
    </span>
  );
}

export function formatINR(val: number | string | null | undefined): string {
  const n = Number(val ?? 0);
  return `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
