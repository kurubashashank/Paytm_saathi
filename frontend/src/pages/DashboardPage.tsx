import {
  AlertTriangle,
  ArrowDownLeft,
  ArrowUpRight,
  Clock,
  Fuel,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Utensils,
  Wallet,
  Zap,
} from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { RiskBadge, SourceBadge, StatusBadge, formatINR } from "../components/Badges";
import type { AlertItem, AnalyticsSummary, GigOverview, Transaction } from "../types";

interface Props {
  daily: AnalyticsSummary | null;
  weekly: AnalyticsSummary | null;
  gigOverview: GigOverview | null;
  recentTxns: Transaction[];
  openAlerts: AlertItem[];
  onSimulate: () => void;
  onReAnalyze: () => void;
  simulating: boolean;
  reAnalyzing: boolean;
  onSelectTxn: (txnId: string) => void;
  onNavigate: (tab: string) => void;
}

export function DashboardPage({
  daily,
  weekly,
  gigOverview,
  recentTxns,
  openAlerts,
  onSimulate,
  onReAnalyze,
  simulating,
  reAnalyzing,
  onSelectTxn,
  onNavigate,
}: Props) {
  const [briefLang, setBriefLang] = useState<"te" | "en">("te");
  const briefingText =
    briefLang === "te"
      ? gigOverview?.daily_briefing_te || daily?.daily_briefing
      : gigOverview?.daily_briefing_en || daily?.daily_briefing;

  const wow = gigOverview?.comparisons.week_over_week;

  return (
    <div className="space-y-6">
      {/* Daily Briefing Hero */}
      <div className="rounded-2xl bg-[#002970] text-white p-6 shadow-sm border border-[#0A3A82]">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#00BAF2]">
                <Sparkles className="w-3.5 h-3.5" />
                Daily Financial Briefing · Synthetic Demo Data
              </div>
              <div className="inline-flex rounded-lg bg-white/10 p-0.5 text-[11px] font-semibold">
                <button
                  onClick={() => setBriefLang("te")}
                  className={`px-2 py-0.5 rounded ${briefLang === "te" ? "bg-[#00BAF2] text-[#002970]" : "text-blue-100"}`}
                >
                  తెలుగు
                </button>
                <button
                  onClick={() => setBriefLang("en")}
                  className={`px-2 py-0.5 rounded ${briefLang === "en" ? "bg-[#00BAF2] text-[#002970]" : "text-blue-100"}`}
                >
                  English
                </button>
              </div>
            </div>
            <h2 className="text-lg md:text-xl font-bold leading-snug">
              {briefingText || "Loading your recorded financial activity..."}
            </h2>
            <p className="text-[11px] text-blue-200">{gigOverview?.profit_disclaimer || daily?.balance_disclaimer}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={onSimulate}
              disabled={simulating}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#00BAF2] hover:bg-[#00a6da] text-[#002970] font-semibold text-sm transition disabled:opacity-60"
            >
              <Zap className="w-4 h-4" />
              {simulating ? "Injecting..." : "Simulate ₹4,500 Debit"}
            </button>
            <button
              onClick={onReAnalyze}
              disabled={reAnalyzing}
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white font-medium text-sm transition disabled:opacity-60"
            >
              <RefreshCw className={`w-4 h-4 ${reAnalyzing ? "animate-spin" : ""}`} />
              {reAnalyzing ? "Scanning..." : "Re-Analyze Risk"}
            </button>
          </div>
        </div>
      </div>

      {/* Primary KPIs: Today */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs font-medium mb-2">
            <span>Today&apos;s Earnings</span>
            <ArrowDownLeft className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{formatINR(daily?.total_income)}</div>
          <div className="text-xs text-slate-500 mt-1">
            {daily?.incoming_transactions ?? 0} credit(s) · Avg/day {formatINR(gigOverview?.insights.average_daily_earnings)}
          </div>
        </div>
        <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs font-medium mb-2">
            <span>Today&apos;s Expenses</span>
            <ArrowUpRight className="w-4 h-4 text-slate-700" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{formatINR(daily?.total_expense)}</div>
          <div className="text-xs text-slate-500 mt-1">{daily?.outgoing_transactions ?? 0} outgoing debit(s)</div>
        </div>
        <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs font-medium mb-2">
            <span>Pending Payouts / Txns</span>
            <Clock className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{gigOverview?.pending_payouts.count ?? daily?.pending_transactions ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">
            {formatINR(gigOverview?.pending_payouts.total_amount)} pending (not fraud)
          </div>
        </div>
        <div
          onClick={() => onNavigate("trust")}
          className="bg-white rounded-xl p-5 border border-amber-200 shadow-sm cursor-pointer hover:border-amber-400 transition"
        >
          <div className="flex items-center justify-between text-amber-800 text-xs font-medium mb-2">
            <span>Open Safety Alerts</span>
            <AlertTriangle className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-amber-900">{daily?.open_alerts_total ?? 0}</div>
          <div className="text-xs text-amber-700 mt-1">Tap to inspect explainable reasons →</div>
        </div>
      </div>

      {/* Gig Worker Weekly / Monthly & Work-Expense Breakdown */}
      {gigOverview && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <div className="bg-white rounded-xl p-4 border border-slate-200">
            <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
              <TrendingUp className="w-3.5 h-3.5 text-teal-600" /> Weekly Summary (7d)
            </div>
            <div className="mt-2 flex justify-between text-sm">
              <span className="text-emerald-700 font-semibold">+{formatINR(gigOverview.weekly.earnings)}</span>
              <span className="text-slate-800 font-semibold">-{formatINR(gigOverview.weekly.expenses)}</span>
            </div>
            <div className="text-[11px] text-slate-500 mt-1">
              Net cash flow: {formatINR(gigOverview.weekly.net_cash_flow)}
              {wow?.earnings_change_pct != null && ` · WoW ${wow.earnings_change_pct > 0 ? "+" : ""}${wow.earnings_change_pct}%`}
            </div>
          </div>

          <div className="bg-white rounded-xl p-4 border border-slate-200">
            <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
              <Wallet className="w-3.5 h-3.5 text-[#002970]" /> Monthly Summary (30d)
            </div>
            <div className="mt-2 flex justify-between text-sm">
              <span className="text-emerald-700 font-semibold">+{formatINR(gigOverview.monthly.earnings)}</span>
              <span className="text-slate-800 font-semibold">-{formatINR(gigOverview.monthly.expenses)}</span>
            </div>
            <div className="text-[11px] text-slate-500 mt-1">
              Highest day: {gigOverview.insights.highest_earning_day.date.slice(5)} ({formatINR(gigOverview.insights.highest_earning_day.amount)})
            </div>
          </div>

          <div className="bg-white rounded-xl p-4 border border-slate-200">
            <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
              <Fuel className="w-3.5 h-3.5 text-[#00BAF2]" /> Weekly Fuel &amp; Work
            </div>
            <div className="text-xl font-bold text-slate-900 mt-1">{formatINR(gigOverview.weekly.fuel_expense)}</div>
            <div className="text-[11px] text-slate-500 mt-0.5">
              Total work-related: {formatINR(gigOverview.weekly.total_work_related_expense)}
            </div>
          </div>

          <div className="bg-white rounded-xl p-4 border border-slate-200">
            <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1.5">
              <Utensils className="w-3.5 h-3.5 text-amber-600" /> Food &amp; Income Verification
            </div>
            <div className="text-xl font-bold text-slate-900 mt-1">{formatINR(gigOverview.weekly.food_expense)}</div>
            <div className="text-[11px] text-slate-500 mt-0.5">
              Confirmed work (30d): {formatINR(gigOverview.monthly.confirmed_work_income)} · Unverified: {formatINR(gigOverview.monthly.unverified_income)}
            </div>
          </div>
        </div>
      )}

      {/* Main Grid: Chart + Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-semibold text-slate-900">7-Day Income vs Expenses</h3>
              <p className="text-xs text-slate-500">
                Recorded net cash flow: {formatINR(weekly?.net_recorded_activity)} (not business profit)
              </p>
            </div>
            <SourceBadge level="SIMULATED" />
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekly?.daily_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => String(v).slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatINR(val)} />
                <Bar dataKey="income" name="Income" fill="#0D9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="expense" name="Expense" fill="#002970" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900">Attention Needed</h3>
            <button onClick={() => onNavigate("trust")} className="text-xs font-semibold text-[#002970] hover:underline">
              View All
            </button>
          </div>
          <div className="space-y-3 flex-1 overflow-y-auto max-h-64">
            {openAlerts.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-40 text-center text-slate-500 text-sm">
                <ShieldCheck className="w-8 h-8 text-emerald-600 mb-2" />
                No open alerts right now.
              </div>
            ) : (
              openAlerts.slice(0, 4).map((a) => (
                <button
                  key={a.alert_id}
                  onClick={() => onSelectTxn(a.transaction_id)}
                  className="w-full text-left p-3 rounded-lg border border-slate-200 hover:border-[#00BAF2] hover:bg-sky-50/40 transition"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <RiskBadge level={a.risk_level} />
                    <span className="text-xs font-semibold text-slate-500">Score {Number(a.risk_score).toFixed(0)}/100</span>
                  </div>
                  <div className="text-sm font-semibold text-slate-900">{a.title}</div>
                  <div className="text-xs text-slate-600 line-clamp-2 mt-0.5">{a.summary}</div>
                </button>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Income Source Verification Breakdown */}
      {gigOverview && gigOverview.income_source_breakdown.length > 0 && (
        <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm">
          <h3 className="font-semibold text-slate-900 mb-3">30-Day Income Sources (Work-Related vs Unverified)</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {gigOverview.income_source_breakdown.map((s) => (
              <div key={s.source} className="p-3 rounded-lg border border-slate-200 bg-slate-50">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-800">{s.source}</span>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded font-semibold ${s.verified_work_source ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>
                    {s.verified_work_source ? "Work Income" : "Unverified"}
                  </span>
                </div>
                <div className="text-lg font-bold text-slate-900 mt-1">{formatINR(s.amount)}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent Transactions */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <h3 className="font-semibold text-slate-900">Recent Transactions</h3>
          <button onClick={() => onNavigate("transactions")} className="text-xs font-semibold text-[#002970] hover:underline">
            Explore Full History →
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
              <tr>
                <th className="text-left px-5 py-3">Time</th>
                <th className="text-left px-5 py-3">Type / Recipient</th>
                <th className="text-left px-5 py-3">Status</th>
                <th className="text-left px-5 py-3">Risk</th>
                <th className="text-left px-5 py-3">Source</th>
                <th className="text-right px-5 py-3">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recentTxns.slice(0, 8).map((t) => (
                <tr
                  key={t.transaction_id}
                  onClick={() => onSelectTxn(t.transaction_id)}
                  className="hover:bg-slate-50 cursor-pointer"
                >
                  <td className="px-5 py-3 text-xs text-slate-500 whitespace-nowrap">
                    {t.transaction_timestamp ? new Date(t.transaction_timestamp).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—"}
                  </td>
                  <td className="px-5 py-3">
                    <div className="font-medium text-slate-900">{t.transaction_type.replaceAll("_", " ")}</div>
                    <div className="text-xs text-slate-500">{t.recipient_id || t.merchant_category || t.transaction_id}</div>
                  </td>
                  <td className="px-5 py-3"><StatusBadge status={t.transaction_status} /></td>
                  <td className="px-5 py-3"><RiskBadge level={t.risk_level} /></td>
                  <td className="px-5 py-3"><SourceBadge level={t.verification_level} /></td>
                  <td className={`px-5 py-3 text-right font-semibold whitespace-nowrap ${t.transaction_direction === "CREDIT" ? "text-emerald-700" : "text-slate-900"}`}>
                    {t.transaction_direction === "CREDIT" ? "+" : "-"}{formatINR(t.amount)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
