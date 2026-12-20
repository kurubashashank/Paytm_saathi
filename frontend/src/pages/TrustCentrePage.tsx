import { AlertTriangle, CheckCircle2, FileWarning, ShieldAlert } from "lucide-react";
import { RiskBadge, SourceBadge, formatINR } from "../components/Badges";
import type { AlertItem } from "../types";

interface Props {
  alerts: AlertItem[];
  onAcknowledge: (alertId: string, status: string) => void;
  onSelectTxn: (txnId: string) => void;
  onStartGrievance: (txnId: string) => void;
}

export function TrustCentrePage({ alerts, onAcknowledge, onSelectTxn, onStartGrievance }: Props) {
  return (
    <div className="space-y-5">
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex gap-3 items-start">
        <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
        <div className="text-sm text-amber-900">
          <div className="font-semibold">Responsible Alert Disclaimer</div>
          <p className="text-xs mt-0.5">
            An unusual transaction alert is <strong>not</strong> confirmation of fraud. Risk scores (0–100) are rule-based anomaly indicators — not fraud probabilities. Always verify with your official bank or authorized payment provider.
          </p>
        </div>
      </div>

      {alerts.length === 0 ? (
        <div className="bg-white rounded-xl p-12 border border-slate-200 text-center text-slate-500">
          <CheckCircle2 className="w-10 h-10 text-emerald-600 mx-auto mb-2" />
          No alerts generated for this worker yet.
        </div>
      ) : (
        <div className="space-y-4">
          {alerts.map((a) => (
            <div key={a.alert_id} className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap mb-1.5">
                    <RiskBadge level={a.risk_level} />
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      Rule Score: {Number(a.risk_score).toFixed(0)}/100
                    </span>
                    <span className="text-xs font-medium px-2 py-0.5 rounded bg-blue-50 text-blue-700">
                      Status: {a.status}
                    </span>
                    {a.transaction && <SourceBadge level={a.transaction.verification_level} />}
                  </div>
                  <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                    <AlertTriangle className="w-5 h-5 text-amber-600" />
                    {a.title}
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Alert ID: <span className="font-mono">{a.alert_id}</span> · Txn: <span className="font-mono">{a.transaction_id}</span> · Engine: {a.model_version}
                  </p>
                </div>
                {a.transaction && (
                  <div className="text-right">
                    <div className="text-2xl font-bold text-slate-900">{formatINR(a.transaction.amount)}</div>
                    <div className="text-xs text-slate-500">{a.transaction.recipient_id || "Unknown recipient"}</div>
                  </div>
                )}
              </div>

              <div className="bg-slate-50 rounded-lg p-3.5 border border-slate-200">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-600 mb-2">Why this transaction was flagged</div>
                <ul className="space-y-1.5">
                  {a.reasons_json.map((r, idx) => (
                    <li key={idx} className="text-sm text-slate-800 flex items-start justify-between gap-3">
                      <span><strong>{r.label}:</strong> {r.detail}</span>
                      <span className="text-xs font-semibold text-amber-800 whitespace-nowrap">+{r.points} pts</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="text-sm text-slate-700">
                <span className="font-semibold text-slate-900">Recommended action: </span>
                {a.recommended_action}
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  onClick={() => onSelectTxn(a.transaction_id)}
                  className="px-3.5 py-2 rounded-lg border border-slate-300 text-slate-800 text-sm font-medium hover:bg-slate-50"
                >
                  Inspect Evidence
                </button>
                <button
                  onClick={() => onStartGrievance(a.transaction_id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#002970] text-white text-sm font-medium hover:bg-[#0A3A82]"
                >
                  <FileWarning className="w-4 h-4" />
                  Prepare Grievance Draft
                </button>
                {a.status === "OPEN" && (
                  <>
                    <button
                      onClick={() => onAcknowledge(a.alert_id, "ACKNOWLEDGED")}
                      className="px-3.5 py-2 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 text-sm font-medium hover:bg-emerald-100"
                    >
                      Mark Reviewed
                    </button>
                    <button
                      onClick={() => onAcknowledge(a.alert_id, "DISMISSED")}
                      className="px-3.5 py-2 rounded-lg text-slate-600 border border-slate-200 text-sm hover:bg-slate-50"
                    >
                      Not Suspicious
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
