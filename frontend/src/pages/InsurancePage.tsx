import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Info,
  RefreshCw,
  ShieldCheck,
  ShieldPlus,
  Wallet,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { InsuranceRecommendation, InsuranceResponse } from "../types";

interface Props {
  userId: string;
}

const FIT_BADGE: Record<string, { label: string; cls: string }> = {
  ESSENTIAL_FIRST: {
    label: "Essential First Step",
    cls: "bg-amber-100 text-amber-800 border-amber-200",
  },
  HIGH_FIT: {
    label: "High Fit",
    cls: "bg-teal-50 text-teal-800 border-teal-200",
  },
  RECOMMENDED: {
    label: "Recommended",
    cls: "bg-blue-50 text-blue-800 border-blue-200",
  },
  OPTIONAL_WHEN_SURPLUS_ALLOWS: {
    label: "When Surplus Allows",
    cls: "bg-slate-100 text-slate-700 border-slate-200",
  },
  OPTIONAL_LATER: {
    label: "Optional Later",
    cls: "bg-slate-100 text-slate-600 border-slate-200",
  },
};

function fmtInr(val: number) {
  return `₹${val.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
}

function RecommendationCard({ item }: { item: InsuranceRecommendation }) {
  const badge = FIT_BADGE[item.fit_level] ?? {
    label: item.fit_level.replaceAll("_", " "),
    cls: "bg-slate-100 text-slate-700 border-slate-200",
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 flex flex-col justify-between gap-4 shadow-sm hover:border-[#00BAF2]/60 transition">
      <div className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {item.category}
            </div>
            <h3 className="text-base font-bold text-[#002970] mt-0.5 leading-snug">
              {item.product_reference}
            </h3>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <span className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${badge.cls}`}>
              {badge.label}
            </span>
            {item.fits_affordability_budget && (
              <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3 h-3" />
                {item.id === "EMERGENCY_BUFFER"
                  ? "No Premium"
                  : item.id === "PMSBY_ACCIDENT" || item.id === "PMJJBY_LIFE"
                  ? "Eligible / Low Cost"
                  : "Fits 5% Budget"}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 bg-[#F4F7FB] rounded-xl px-3.5 py-2.5 border border-slate-100">
          <div>
            <span className="text-xs text-slate-500">Indicative Annual: </span>
            <span className="text-sm font-extrabold text-slate-900">
              {item.indicative_annual_premium === 0 ? "₹0 (Reserve)" : `${fmtInr(item.indicative_annual_premium)}/yr`}
            </span>
          </div>
          {item.indicative_monthly_cost > 0 && (
            <div className="text-xs text-slate-600">
              (~{fmtInr(item.indicative_monthly_cost)}/mo)
            </div>
          )}
        </div>

        <div className="text-sm text-slate-700">
          <span className="font-semibold text-slate-900">Coverage: </span>
          {item.coverage_summary}
        </div>

        <div className="text-sm text-slate-700 bg-blue-50/60 border border-blue-100 rounded-xl p-3">
          <span className="font-semibold text-[#002970]">Why it fits you: </span>
          {item.why_it_fits_you}
        </div>

        <div className="text-xs text-slate-500">
          <span className="font-semibold text-slate-700">Eligibility & Verification: </span>
          {item.eligibility_note}
        </div>
      </div>

      <div className="pt-3 border-t border-slate-100 flex items-center justify-between gap-2 text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1.5 font-medium text-slate-600">
          <ExternalLink className="w-3.5 h-3.5 text-[#00BAF2]" />
          {item.official_source}
        </span>
      </div>
    </div>
  );
}

export function InsurancePage({ userId }: Props) {
  const [data, setData] = useState<InsuranceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [savingsInput, setSavingsInput] = useState("");
  const [ageInput, setAgeInput] = useState("");
  const [hasDependents, setHasDependents] = useState(true);

  const fetchRecommendations = useCallback(
    async (opts?: { monthly_savings?: number; age?: number; has_dependents?: boolean }) => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getInsuranceRecommendations(userId, opts);
        setData(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load insurance suitability assessment.");
      } finally {
        setLoading(false);
      }
    },
    [userId]
  );

  useEffect(() => {
    fetchRecommendations({ has_dependents: true });
  }, [fetchRecommendations]);

  const handleCalculate = (e: React.FormEvent) => {
    e.preventDefault();
    const parsedSavings = savingsInput.trim() === "" ? undefined : Number(savingsInput);
    const parsedAge = ageInput.trim() === "" ? undefined : Number(ageInput);

    if (parsedSavings !== undefined && (Number.isNaN(parsedSavings) || parsedSavings < 0)) {
      setError("Monthly savings must be a non-negative number.");
      return;
    }
    if (parsedAge !== undefined && (Number.isNaN(parsedAge) || parsedAge < 18 || parsedAge > 80)) {
      setError("Age must be between 18 and 80 years.");
      return;
    }

    fetchRecommendations({
      monthly_savings: parsedSavings,
      age: parsedAge,
      has_dependents: hasDependents,
    });
  };

  const handleResetInputs = () => {
    setSavingsInput("");
    setAgeInput("");
    setHasDependents(true);
    fetchRecommendations({ has_dependents: true });
  };

  const fb = data?.financial_basis;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-gradient-to-r from-[#002970] to-[#00449E] text-white rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#00BAF2]">
              <ShieldPlus className="w-4 h-4" />
              RBI & IRDAI Guideline-Aligned Suitability
            </div>
            <h2 className="text-xl md:text-2xl font-extrabold">
              Insurance Fit From Your Savings & Expenses
            </h2>
            <p className="text-sm text-blue-100 max-w-2xl">
              Need-based, educational protection guidance derived from your recorded monthly earnings,
              expenses, and work category — capping indicative affordability at a conservative 5% of
              monthly surplus.
            </p>
          </div>
          <div className="bg-white/10 border border-white/20 rounded-xl px-4 py-3 text-xs space-y-1 shrink-0">
            <div className="font-semibold text-[#00BAF2]">Non-Brokerage Notice</div>
            <div className="text-blue-100">Educational guidance only</div>
            <div className="text-blue-100">No auto-bundling or quotes</div>
          </div>
        </div>
      </div>

      {/* Optional Calculator Inputs */}
      <form
        onSubmit={handleCalculate}
        className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4"
      >
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Personalize Your Suitability Check (Optional)
            </h3>
            <p className="text-xs text-slate-500">
              Leave Monthly Savings blank to use your recorded monthly cash-flow surplus from the database.
            </p>
          </div>
          <button
            type="button"
            onClick={handleResetInputs}
            className="text-xs font-semibold text-slate-600 hover:text-[#002970] inline-flex items-center gap-1"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Reset to DB Basis
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end">
          <label className="block space-y-1">
            <span className="text-xs font-semibold text-slate-700">Monthly Actual Savings (₹)</span>
            <input
              type="number"
              min={0}
              max={5000000}
              step="100"
              value={savingsInput}
              onChange={(e) => setSavingsInput(e.target.value)}
              placeholder={fb ? `DB surplus: ${Math.max(0, fb.recorded_net_cash_flow)}` : "e.g. 5000"}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
            />
          </label>

          <label className="block space-y-1">
            <span className="text-xs font-semibold text-slate-700">Age (18–80)</span>
            <input
              type="number"
              min={18}
              max={80}
              value={ageInput}
              onChange={(e) => setAgeInput(e.target.value)}
              placeholder="e.g. 30"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
            />
          </label>

          <label className="flex items-center gap-2.5 h-[38px] px-3 rounded-xl border border-slate-200 bg-slate-50 cursor-pointer">
            <input
              type="checkbox"
              checked={hasDependents}
              onChange={(e) => setHasDependents(e.target.checked)}
              className="w-4 h-4 accent-[#002970]"
            />
            <span className="text-sm font-medium text-slate-700">I have financial dependents</span>
          </label>

          <button
            type="submit"
            disabled={loading}
            className="h-[38px] rounded-xl bg-[#002970] hover:bg-[#001d52] disabled:opacity-60 text-white text-sm font-semibold px-4 transition"
          >
            {loading ? "Calculating..." : "Update Fit Assessment"}
          </button>
        </div>
      </form>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 rounded-xl px-4 py-3 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !data && (
        <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">
          Computing RBI & IRDAI suitability assessment from your recorded transactions...
        </div>
      )}

      {data && fb && (
        <>
          {/* Financial Basis Summary Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Monthly Earnings</div>
              <div className="text-lg font-extrabold text-emerald-700 mt-1">
                {fmtInr(fb.monthly_earnings)}
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">Recorded DB credits</div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Monthly Expenses</div>
              <div className="text-lg font-extrabold text-slate-900 mt-1">
                {fmtInr(fb.monthly_expenses)}
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">
                Fuel: {fmtInr(fb.monthly_fuel_expense)}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Recorded Surplus</div>
              <div className={`text-lg font-extrabold mt-1 ${fb.recorded_net_cash_flow >= 0 ? "text-[#002970]" : "text-red-600"}`}>
                {fmtInr(fb.recorded_net_cash_flow)}
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">Earnings − Expenses</div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500 flex items-center gap-1">
                <Wallet className="w-3.5 h-3.5 text-[#00BAF2]" /> Effective Savings Basis
              </div>
              <div className="text-lg font-extrabold text-[#002970] mt-1">
                {fmtInr(fb.effective_monthly_savings)}
              </div>
              <div className="mt-1">
                <span className="inline-block text-[10px] font-semibold px-2 py-0.5 rounded-full bg-blue-50 text-blue-800 border border-blue-200">
                  {fb.savings_source === "USER_ENTERED_SAVINGS" ? "USER ENTERED" : "DB CASH FLOW"}
                </span>
              </div>
            </div>

            <div className="bg-teal-50 rounded-2xl border border-teal-200 p-4 shadow-sm">
              <div className="text-xs font-semibold text-teal-800">Conservative 5% Budget</div>
              <div className="text-lg font-extrabold text-teal-900 mt-1">
                {fmtInr(fb.conservative_annual_insurance_budget_5pct)}/yr
              </div>
              <div className="text-[11px] text-teal-700 mt-0.5">
                {fmtInr(fb.conservative_monthly_insurance_budget_5pct)}/mo suitability cap
              </div>
            </div>
          </div>

          {fb.tight_cash_flow && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 text-sm text-amber-900 flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-amber-700" />
              <div>
                <span className="font-bold">Tight Cash-Flow Guardrail Active: </span>
                Your effective savings basis is under ₹1,500/month. Under RBI&apos;s Right to Suitability,
                build an emergency cash buffer first and prioritize low-cost Govt. micro-schemes (PMSBY
                ₹20/yr, PMJJBY ₹436/yr) before considering commercial premiums.
              </div>
            </div>
          )}

          {/* Recommendations Grid */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-bold text-slate-900">
                Matched Protection Options ({data.recommendations.length})
              </h3>
              <span className="text-xs text-slate-500 capitalize">
                Profile: {data.display_name} · {data.worker_category.replaceAll("_", " ")}
              </span>
            </div>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {data.recommendations.map((rec) => (
                <RecommendationCard key={rec.id} item={rec} />
              ))}
            </div>
          </div>

          {/* RBI & IRDAI Compliance Checklist */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-teal-600" />
              <h3 className="text-base font-bold text-[#002970]">
                RBI & IRDAI Consumer Protection Checklist
              </h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {data.regulatory_checklist.map((item) => (
                <div
                  key={`${item.authority}-${item.principle}`}
                  className="rounded-xl border border-slate-200 bg-[#F4F7FB] p-3.5 space-y-1"
                >
                  <div className="text-[10px] font-bold uppercase tracking-wider text-teal-700">
                    {item.authority}
                  </div>
                  <div className="text-sm font-bold text-slate-900">{item.principle}</div>
                  <div className="text-xs text-slate-600 leading-relaxed">{item.detail}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Mandatory Non-Brokerage Disclaimer */}
          <div className="bg-slate-900 text-slate-200 rounded-2xl p-4 flex items-start gap-3 text-xs leading-relaxed">
            <Info className="w-4 h-4 text-[#00BAF2] shrink-0 mt-0.5" />
            <div>
              <span className="font-bold text-white">Important Regulatory Disclaimer: </span>
              {data.disclaimer}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
