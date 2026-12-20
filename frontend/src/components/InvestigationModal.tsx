import { FileWarning, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { RiskBadge, SourceBadge, StatusBadge, formatINR } from "../components/Badges";
import type { Transaction } from "../types";

export function InvestigationModal({
  userId,
  transactionId,
  onClose,
  onStartGrievance,
}: {
  userId: string;
  transactionId: string;
  onClose: () => void;
  onStartGrievance: (txnId: string) => void;
}) {
  const [txn, setTxn] = useState<Transaction | null>(null);
  const [risk, setRisk] = useState<{
    risk_score: number;
    risk_level: string;
    risk_reasons: { code: string; label: string; points: number; detail: string }[];
    explanation: string;
    recommended_action: string;
    features: Record<string, unknown>;
    model_version: string;
    disclaimer: string;
  } | null>(null);

  useEffect(() => {
    api.getTransaction(userId, transactionId).then(setTxn).catch(() => null);
    api.getTransactionRisk(userId, transactionId).then(setRisk).catch(() => null);
  }, [userId, transactionId]);

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-end">
      <div className="w-full max-w-xl bg-white h-full overflow-y-auto p-6 shadow-2xl space-y-5">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div>
            <div className="text-xs font-mono text-slate-500">{transactionId}</div>
            <h2 className="text-xl font-bold text-slate-900">Transaction Investigation</h2>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-100"><X className="w-5 h-5" /></button>
        </div>

        {txn && (
          <div className="bg-slate-50 rounded-xl p-4 border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <div className="text-3xl font-bold text-slate-900">{formatINR(txn.amount)}</div>
              <StatusBadge status={txn.transaction_status} />
            </div>
            <div className="flex flex-wrap gap-2">
              <RiskBadge level={txn.risk_level} />
              <SourceBadge level={txn.verification_level} />
              <span className="text-xs px-2 py-0.5 rounded bg-white border border-slate-200">{txn.source_dataset}</span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs text-slate-700 pt-2">
              <div><span className="text-slate-500">Direction:</span> <strong>{txn.transaction_direction || "—"}</strong></div>
              <div><span className="text-slate-500">Type:</span> <strong>{txn.transaction_type}</strong></div>
              <div><span className="text-slate-500">Recipient:</span> <strong className="font-mono">{txn.recipient_id || "—"}</strong></div>
              <div><span className="text-slate-500">Channel:</span> <strong>{txn.payment_channel || "—"}</strong></div>
              <div><span className="text-slate-500">Reference/UTR:</span> <strong className="font-mono">{txn.reference_number || "N/A"}</strong></div>
              <div><span className="text-slate-500">Status Source:</span> <strong>{txn.status_source}</strong></div>
            </div>
            {txn.note && <div className="text-xs text-slate-600 italic">{txn.note}</div>}
          </div>
        )}

        {risk && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900">Risk Breakdown ({risk.model_version})</h3>
              <span className="text-sm font-bold text-[#002970]">Score: {risk.risk_score.toFixed(0)}/100</span>
            </div>
            <p className="text-sm text-slate-700">{risk.explanation}</p>
            {risk.risk_reasons.length > 0 && (
              <div className="space-y-2">
                {risk.risk_reasons.map((r, i) => (
                  <div key={i} className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs">
                    <div className="flex justify-between font-semibold text-amber-900">
                      <span>{r.label}</span>
                      <span>+{r.points} pts</span>
                    </div>
                    <div className="text-amber-800 mt-0.5">{r.detail}</div>
                  </div>
                ))}
              </div>
            )}
            <div className="text-xs bg-slate-50 border border-slate-200 rounded-lg p-3">
              <strong>Recommended Action:</strong> {risk.recommended_action}
            </div>
            <div className="text-[11px] text-slate-500">{risk.disclaimer}</div>
          </div>
        )}

        <div className="flex gap-2 pt-2 border-t border-slate-200">
          <button
            onClick={() => { onClose(); onStartGrievance(transactionId); }}
            className="flex-1 inline-flex items-center justify-center gap-2 py-2.5 rounded-lg bg-[#002970] text-white text-sm font-semibold hover:bg-[#0A3A82]"
          >
            <FileWarning className="w-4 h-4" /> Prepare Grievance Draft
          </button>
          <button onClick={onClose} className="px-4 py-2.5 rounded-lg border border-slate-300 text-sm">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
