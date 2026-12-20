import { Camera, Copy, FileText, ShieldCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { SourceBadge } from "../components/Badges";
import type { Grievance, Transaction } from "../types";

interface Props {
  userId: string;
  grievances: Grievance[];
  transactions: Transaction[];
  preselectedTxnId: string | null;
  onCreated: () => void;
}

const CATEGORIES = [
  "UNAUTHORIZED_TRANSACTION",
  "DEBITED_BUT_NOT_CREDITED",
  "PENDING_UPI_TRANSACTION",
  "FAILED_DEBITED",
  "DUPLICATE_PAYMENT",
  "SUSPICIOUS_PAYMENT_REQUEST",
  "UNKNOWN_RECIPIENT",
  "PAYMENT_REVERSAL",
  "REFUND_NOT_RECEIVED",
  "TRANSACTION_STATUS_DISAGREEMENT",
  "SUSPICIOUS_TRANSACTION",
  "FAILED_TRANSACTION",
  "GENERAL_PAYMENT_ISSUE",
];

export function GrievancePage({ userId, grievances, transactions, preselectedTxnId, onCreated }: Props) {
  const [txnId, setTxnId] = useState(preselectedTxnId || "");
  useEffect(() => {
    if (preselectedTxnId) setTxnId(preselectedTxnId);
  }, [preselectedTxnId]);
  const [category, setCategory] = useState("UNAUTHORIZED_TRANSACTION");
  const [statement, setStatement] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [ocrInfo, setOcrInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!statement.trim()) return;
    setSubmitting(true);
    setMsg(null);
    try {
      const g = await api.createGrievance(userId, {
        transaction_id: txnId || null,
        category,
        user_statement: statement,
        evidence_notes: note ? [note] : [],
      });
      setMsg(`Complaint draft created: ${g.case_id}. This draft has NOT been submitted externally to any bank or NPCI.`);
      setStatement("");
      setNote("");
      onCreated();
    } catch (err) {
      setMsg(`Error: ${err instanceof Error ? err.message : "failed"}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleScreenshot = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      const res = await api.uploadScreenshot(userId, f);
      setOcrInfo(`${res.filename} (${res.ocr_status}): ${res.message}`);
      setNote((prev) => `${prev ? prev + " | " : ""}Screenshot attached: ${res.filename} [USER_PROVIDED, not proof of settlement]`);
    } catch (err) {
      setOcrInfo(`Screenshot error: ${err instanceof Error ? err.message : "failed"}`);
    }
    e.target.value = "";
  };

  const markReady = async (caseId: string, nextStatus: string) => {
    await api.updateGrievance(userId, caseId, nextStatus);
    onCreated();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
      {/* Create Form */}
      <form onSubmit={handleCreate} className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4 h-fit">
        <div>
          <h3 className="font-bold text-slate-900">Prepare Grievance Draft</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Organizes evidence & draft text. Does NOT submit to banks or NPCI.
          </p>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Linked Transaction (optional)</label>
          <select value={txnId} onChange={(e) => setTxnId(e.target.value)} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
            <option value="">— General issue (no linked txn) —</option>
            {transactions.slice(0, 40).map((t) => (
              <option key={t.transaction_id} value={t.transaction_id}>
                {t.transaction_id} · ₹{Number(t.amount).toLocaleString("en-IN")} · {t.transaction_status} ({t.risk_level})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Issue Category</label>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c.replaceAll("_", " ")}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Describe What Happened</label>
          <textarea
            value={statement}
            onChange={(e) => setStatement(e.target.value)}
            rows={4}
            required
            placeholder="e.g., I did not authorize this ₹4,500 transfer to an unknown recipient."
            className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Evidence Note / Screenshot</label>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional note (e.g., UTR checked in bank app)"
            className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 mb-2"
          />
          <input ref={fileRef} type="file" accept="image/*" onChange={handleScreenshot} className="hidden" />
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50"
          >
            <Camera className="w-3.5 h-3.5" /> Attach Payment Screenshot (OCR check)
          </button>
          {ocrInfo && <div className="mt-2 text-[11px] bg-sky-50 border border-sky-200 text-sky-900 rounded p-2">{ocrInfo}</div>}
        </div>

        {msg && <div className="text-xs bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-lg p-3">{msg}</div>}

        <button
          type="submit"
          disabled={submitting}
          className="w-full py-2.5 rounded-lg bg-[#002970] hover:bg-[#0A3A82] text-white text-sm font-semibold transition"
        >
          {submitting ? "Generating Draft..." : "Generate Complaint Draft"}
        </button>
      </form>

      {/* Case List */}
      <div className="lg:col-span-3 space-y-4">
        <h3 className="font-bold text-slate-900">Your Grievance Cases ({grievances.length})</h3>
        {grievances.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-500 text-sm">
            <FileText className="w-8 h-8 text-slate-400 mx-auto mb-2" />
            No grievance drafts yet. Select a transaction and create a draft on the left.
          </div>
        ) : (
          grievances.map((g) => (
            <div key={g.case_id} className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold text-[#002970]">{g.case_id}</span>
                  <div className="font-semibold text-slate-900">{g.category.replaceAll("_", " ")}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-800 border border-blue-200">
                    {g.status}
                  </span>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                    {g.submitted_externally ? "Submitted" : "Draft Only (Not Sent Externally)"}
                  </span>
                </div>
              </div>

              <pre className="whitespace-pre-wrap text-xs bg-slate-50 border border-slate-200 rounded-lg p-3 font-sans text-slate-800">
                {g.complaint_draft}
              </pre>

              <div className="text-xs text-slate-700 bg-teal-50/70 border border-teal-200 rounded-lg p-3">
                <div className="font-semibold text-teal-900 mb-1 flex items-center gap-1">
                  <ShieldCheck className="w-3.5 h-3.5" /> Policy Guidance
                </div>
                {g.policy_guidance}
              </div>

              {g.evidence_items.length > 0 && (
                <div className="space-y-1">
                  <div className="text-xs font-semibold text-slate-600">Attached Evidence</div>
                  {g.evidence_items.map((ev) => (
                    <div key={ev.id} className="text-xs flex items-center justify-between bg-slate-50 px-3 py-1.5 rounded border border-slate-100">
                      <span>{ev.description}</span>
                      <SourceBadge level={ev.verification_level} />
                    </div>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => navigator.clipboard?.writeText(g.complaint_draft)}
                  className="inline-flex items-center gap-1 text-xs px-3 py-1.5 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50"
                >
                  <Copy className="w-3.5 h-3.5" /> Copy Draft
                </button>
                {g.status === "DRAFT" && (
                  <button onClick={() => markReady(g.case_id, "READY_TO_SUBMIT")} className="text-xs px-3 py-1.5 rounded-lg bg-[#002970] text-white font-medium">
                    Mark Ready for Official Bank Submission
                  </button>
                )}
                {g.status !== "RESOLVED_DEMO" && (
                  <button onClick={() => markReady(g.case_id, "RESOLVED_DEMO")} className="text-xs px-3 py-1.5 rounded-lg border border-slate-300 text-slate-700">
                    Mark Resolved (Demo)
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
