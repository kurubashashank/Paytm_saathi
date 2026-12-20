import { Search, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "../api";
import { RiskBadge, SourceBadge, StatusBadge, formatINR } from "../components/Badges";
import type { Transaction } from "../types";

interface Props {
  userId: string;
  items: Transaction[];
  total: number;
  search: string;
  statusFilter: string;
  riskFilter: string;
  directionFilter: string;
  onSearchChange: (v: string) => void;
  onStatusChange: (v: string) => void;
  onRiskChange: (v: string) => void;
  onDirectionChange: (v: string) => void;
  onSelectTxn: (id: string) => void;
  onRefresh: () => void;
}

export function TransactionsPage({
  userId,
  items,
  total,
  search,
  statusFilter,
  riskFilter,
  directionFilter,
  onSearchChange,
  onStatusChange,
  onRiskChange,
  onDirectionChange,
  onSelectTxn,
  onRefresh,
}: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  const handleCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      const res = await api.uploadCsv(userId, f);
      setUploadMsg(`Imported ${res.accepted_rows} valid row(s), rejected ${res.rejected_rows}. Marked as ${res.verification_level}.`);
      onRefresh();
    } catch (err) {
      setUploadMsg(`Upload error: ${err instanceof Error ? err.message : "failed"}`);
    }
    e.target.value = "";
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl p-4 border border-slate-200 shadow-sm flex flex-col lg:flex-row lg:items-center gap-3 justify-between">
        <div className="flex flex-wrap items-center gap-2 flex-1">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search ID, recipient, category, UTR..."
              className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
            />
          </div>
          <select value={directionFilter} onChange={(e) => onDirectionChange(e.target.value)} className="px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
            <option value="">All Directions</option>
            <option value="CREDIT">Credits (Income)</option>
            <option value="DEBIT">Debits (Expense)</option>
          </select>
          <select value={statusFilter} onChange={(e) => onStatusChange(e.target.value)} className="px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
            <option value="">All Statuses</option>
            <option value="SUCCESS">Success</option>
            <option value="PENDING">Pending</option>
            <option value="FAILED">Failed</option>
            <option value="REVERSED">Reversed</option>
          </select>
          <select value={riskFilter} onChange={(e) => onRiskChange(e.target.value)} className="px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
            <option value="">All Risk Levels</option>
            <option value="HIGH_PRIORITY">High Priority</option>
            <option value="REQUIRES_ATTENTION">Needs Review</option>
            <option value="INFORMATIONAL">Informational</option>
            <option value="NORMAL">Normal</option>
          </select>
        </div>
        <div>
          <input ref={fileRef} type="file" accept=".csv" onChange={handleCsv} className="hidden" />
          <button
            onClick={() => fileRef.current?.click()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#002970] text-white text-sm font-medium hover:bg-[#0A3A82] transition"
          >
            <Upload className="w-4 h-4" />
            Upload CSV
          </button>
        </div>
      </div>

      {uploadMsg && (
        <div className="px-4 py-2.5 rounded-lg bg-teal-50 border border-teal-200 text-teal-800 text-sm">
          {uploadMsg}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-100 text-xs text-slate-500 flex justify-between">
          <span>Showing {items.length} of {total} recorded transactions</span>
          <span>Click any row to open full investigation</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
              <tr>
                <th className="text-left px-4 py-3">Transaction ID</th>
                <th className="text-left px-4 py-3">Date / Time</th>
                <th className="text-left px-4 py-3">Type / Recipient</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Risk</th>
                <th className="text-left px-4 py-3">Source</th>
                <th className="text-right px-4 py-3">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((t) => (
                <tr key={t.transaction_id} onClick={() => onSelectTxn(t.transaction_id)} className="hover:bg-sky-50/40 cursor-pointer">
                  <td className="px-4 py-3 font-mono text-xs text-[#002970]">{t.transaction_id}</td>
                  <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                    {t.transaction_timestamp ? new Date(t.transaction_timestamp).toLocaleString("en-IN") : "Step-only (no date)"}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{t.transaction_type.replaceAll("_", " ")}</div>
                    <div className="text-xs text-slate-500">{t.recipient_id || t.merchant_category || "—"}</div>
                  </td>
                  <td className="px-4 py-3"><StatusBadge status={t.transaction_status} /></td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <RiskBadge level={t.risk_level} />
                      <span className="text-xs text-slate-500">{Number(t.risk_score).toFixed(0)}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3"><SourceBadge level={t.verification_level} /></td>
                  <td className={`px-4 py-3 text-right font-semibold whitespace-nowrap ${t.transaction_direction === "CREDIT" ? "text-emerald-700" : "text-slate-900"}`}>
                    {t.transaction_direction === "CREDIT" ? "+" : "-"}{formatINR(t.amount)}
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500 text-sm">
                    No matching transactions found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
