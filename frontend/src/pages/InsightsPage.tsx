import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatINR } from "../components/Badges";
import type { AnalyticsSummary } from "../types";

const COLORS = ["#002970", "#00BAF2", "#0D9488", "#2563EB", "#64748B", "#0891B2", "#334155"];

export function InsightsPage({
  daily,
  weekly,
  monthly,
}: {
  daily: AnalyticsSummary | null;
  weekly: AnalyticsSummary | null;
  monthly: AnalyticsSummary | null;
}) {
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("weekly");
  const data = period === "daily" ? daily : period === "weekly" ? weekly : monthly;

  const statusRows = Object.entries(data?.status_distribution || {}).map(([name, value]) => ({ name, value }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Financial Insights</h2>
          <p className="text-xs text-slate-500">{data?.balance_disclaimer}</p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-300 bg-white p-1">
          {(["daily", "weekly", "monthly"] as const).map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={`px-3.5 py-1.5 rounded-md text-xs font-semibold capitalize transition ${period === p ? "bg-[#002970] text-white" : "text-slate-600 hover:bg-slate-50"}`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl p-5 border border-slate-200">
          <div className="text-xs text-slate-500">Total Income ({period})</div>
          <div className="text-2xl font-bold text-emerald-700 mt-1">{formatINR(data?.total_income)}</div>
        </div>
        <div className="bg-white rounded-xl p-5 border border-slate-200">
          <div className="text-xs text-slate-500">Total Expenses ({period})</div>
          <div className="text-2xl font-bold text-slate-900 mt-1">{formatINR(data?.total_expense)}</div>
        </div>
        <div className="bg-white rounded-xl p-5 border border-slate-200">
          <div className="text-xs text-slate-500">Net Recorded Activity</div>
          <div className="text-2xl font-bold text-[#002970] mt-1">{formatINR(data?.net_recorded_activity)}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl p-5 border border-slate-200">
          <h3 className="font-semibold text-slate-900 mb-3">Income vs Expense Trend</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data?.daily_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => String(v).slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => formatINR(v)} />
                <Line type="monotone" dataKey="income" name="Income" stroke="#0D9488" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="expense" name="Expense" stroke="#002970" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl p-5 border border-slate-200">
          <h3 className="font-semibold text-slate-900 mb-3">Spending by Category</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.spending_by_category || []} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="category" width={95} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => formatINR(v)} />
                <Bar dataKey="amount" fill="#00BAF2" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-xl p-5 border border-slate-200">
        <h3 className="font-semibold text-slate-900 mb-3">Transaction Status Distribution</h3>
        <div className="h-56 flex flex-col sm:flex-row items-center gap-6">
          <div className="w-full sm:w-1/2 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={statusRows} dataKey="value" nameKey="name" innerRadius={48} outerRadius={80}>
                  {statusRows.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="space-y-2 text-sm">
            {statusRows.map((s, i) => (
              <div key={s.name} className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />
                <span className="font-medium text-slate-800">{s.name}:</span>
                <span className="text-slate-600">{s.value}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
