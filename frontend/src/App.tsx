import {
  BarChart3,
  Bot,
  FileWarning,
  LayoutDashboard,
  List,
  LogOut,
  Menu,
  Settings,
  ShieldAlert,
  ShieldCheck,
  ShieldPlus,
  X,
} from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { api, getSavedToken, saveToken, type AuthSession, type AuthUser } from "./api";
import { LoginPage } from "./pages/LoginPage";
import type { AlertItem, AnalyticsSummary, GigOverview, Grievance, Transaction, WorkerProfileData } from "./types";

const InvestigationModal = lazy(() =>
  import("./components/InvestigationModal").then((m) => ({ default: m.InvestigationModal }))
);
const AssistantPage = lazy(() =>
  import("./pages/AssistantPage").then((m) => ({ default: m.AssistantPage }))
);
const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const GrievancePage = lazy(() =>
  import("./pages/GrievancePage").then((m) => ({ default: m.GrievancePage }))
);
const InsightsPage = lazy(() =>
  import("./pages/InsightsPage").then((m) => ({ default: m.InsightsPage }))
);
const InsurancePage = lazy(() =>
  import("./pages/InsurancePage").then((m) => ({ default: m.InsurancePage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);
const TransactionsPage = lazy(() =>
  import("./pages/TransactionsPage").then((m) => ({ default: m.TransactionsPage }))
);
const TrustCentrePage = lazy(() =>
  import("./pages/TrustCentrePage").then((m) => ({ default: m.TrustCentrePage }))
);

function ViewFallback() {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
      Loading view...
    </div>
  );
}

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "transactions", label: "Transactions", icon: List },
  { id: "trust", label: "Trust Centre", icon: ShieldAlert },
  { id: "assistant", label: "AI Assistant", icon: Bot },
  { id: "grievances", label: "Grievance Centre", icon: FileWarning },
  { id: "insights", label: "Financial Insights", icon: BarChart3 },
  { id: "insurance", label: "Insurance Fit", icon: ShieldPlus },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function App() {
  const [activeUser, setActiveUser] = useState<AuthUser | null>(null);
  const [authChecking, setAuthChecking] = useState(Boolean(getSavedToken()));
  const [language, setLanguage] = useState("te");
  const [tab, setTab] = useState("dashboard");
  const [mobileMenu, setMobileMenu] = useState(false);

  const [daily, setDaily] = useState<AnalyticsSummary | null>(null);
  const [weekly, setWeekly] = useState<AnalyticsSummary | null>(null);
  const [monthly, setMonthly] = useState<AnalyticsSummary | null>(null);
  const [gigOverview, setGigOverview] = useState<GigOverview | null>(null);
  const [txns, setTxns] = useState<Transaction[]>([]);
  const [txnTotal, setTxnTotal] = useState(0);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [grievances, setGrievances] = useState<Grievance[]>([]);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [directionFilter, setDirectionFilter] = useState("");

  const [investigateId, setInvestigateId] = useState<string | null>(null);
  const [grievanceTxnId, setGrievanceTxnId] = useState<string | null>(null);
  const [simulating, setSimulating] = useState(false);
  const [reAnalyzing, setReAnalyzing] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    const token = getSavedToken();
    if (!token) {
      setAuthChecking(false);
      return;
    }
    api.authMe()
      .then((u) => {
        setActiveUser(u);
        setLanguage(u.preferred_language || "te");
      })
      .catch(() => saveToken(null))
      .finally(() => setAuthChecking(false));
  }, []);

  const loadAll = useCallback(async (uid: string) => {
    const [d, w, m, go, t, a, g] = await Promise.all([
      api.getDailyAnalytics(uid),
      api.getWeeklyAnalytics(uid),
      api.getMonthlyAnalytics(uid),
      api.getGigOverview(uid),
      api.getTransactions(uid, {
        search,
        status: statusFilter,
        risk_level: riskFilter,
        direction: directionFilter,
        page_size: 50,
      }),
      api.getAlerts(uid),
      api.getGrievances(uid),
    ]);
    setDaily(d);
    setWeekly(w);
    setMonthly(m);
    setGigOverview(go);
    setTxns(t.items);
    setTxnTotal(t.total);
    setAlerts(a);
    setGrievances(g);
  }, [search, statusFilter, riskFilter, directionFilter]);

  useEffect(() => {
    if (activeUser) {
      loadAll(activeUser.user_id).catch(() => null);
    }
  }, [activeUser, loadAll]);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const handleSimulate = async () => {
    if (!activeUser) return;
    setSimulating(true);
    try {
      const res = await api.simulateIncoming(activeUser.user_id, 4500);
      showToast(`Simulated ₹4,500 debit ingested → ${res.risk.risk_level} (Score ${res.risk.risk_score}/100).`);
      await loadAll(activeUser.user_id);
    } finally {
      setSimulating(false);
    }
  };

  const handleReAnalyze = async () => {
    if (!activeUser) return;
    setReAnalyzing(true);
    try {
      const res = await api.reAnalyzeRisk(activeUser.user_id);
      showToast(`Re-analyzed ${res.evaluated_count} transaction(s) with rules-v1.0.`);
      await loadAll(activeUser.user_id);
    } finally {
      setReAnalyzing(false);
    }
  };

  const handleAcknowledge = async (alertId: string, status: string) => {
    if (!activeUser) return;
    await api.acknowledgeAlert(activeUser.user_id, alertId, status);
    showToast(`Alert marked ${status}.`);
    await loadAll(activeUser.user_id);
  };

  const handleResetDemo = async () => {
    if (!activeUser) return;
    await api.resetDemo(activeUser.user_id);
    showToast("Demo dataset reset to clean seeded state.");
    await loadAll(activeUser.user_id);
  };

  const startGrievance = (tid: string) => {
    setGrievanceTxnId(tid);
    setTab("grievances");
  };

  const handleAuthenticated = (session: AuthSession) => {
    saveToken(session.token);
    setActiveUser(session.user);
    setLanguage(session.user.preferred_language || language);
    if (session.email_notification?.sent) {
      showToast(`Signed in. Email alert sent to ${session.user.email}.`);
    }
  };

  const handleLogout = () => {
    saveToken(null);
    setActiveUser(null);
    setDaily(null);
    setWeekly(null);
    setMonthly(null);
    setGigOverview(null);
    setTxns([]);
    setTxnTotal(0);
    setAlerts([]);
    setGrievances([]);
    setInvestigateId(null);
    setGrievanceTxnId(null);
    setMobileMenu(false);
    setTab("dashboard");
  };

  if (authChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#002970] text-white text-sm">
        Verifying secure Paytm Saathi session...
      </div>
    );
  }

  // Screen 1: Mandatory Separate Login for Personal Users & Gig Workers
  if (!activeUser) {
    return (
      <LoginPage
        language={language}
        onLanguageChange={setLanguage}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  const openAlerts = alerts.filter((a) => a.status === "OPEN");

  return (
    <div className="min-h-screen flex bg-[#F4F7FB]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex w-64 flex-col bg-[#002970] text-white shrink-0">
        <div className="px-6 py-5 border-b border-white/10 flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-[#00BAF2] text-[#002970] flex items-center justify-center font-bold">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <div className="font-extrabold text-base leading-tight">Paytm Saathi</div>
            <div className="text-[10px] uppercase tracking-wider text-blue-200">Financial Safety</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                tab === id ? "bg-[#00BAF2] text-[#002970] font-semibold" : "text-blue-100 hover:bg-white/10"
              }`}
            >
              <span className="flex items-center gap-3">
                <Icon className="w-4 h-4" />
                {label}
              </span>
              {id === "trust" && openAlerts.length > 0 && (
                <span className="text-[11px] font-bold px-1.5 py-0.5 rounded-full bg-amber-400 text-[#002970]">
                  {openAlerts.length}
                </span>
              )}
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-white/10 space-y-2">
          <div className="text-xs">
            <div className="font-semibold">{activeUser.display_name}</div>
            <div className="text-[10px] uppercase tracking-wider text-[#00BAF2] mt-0.5">
              {activeUser.role === "GIG_WORKER" ? "Gig Worker" : "Personal User"} · {activeUser.mobile_masked || activeUser.user_id}
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 py-2 rounded-lg bg-white/10 hover:bg-white/20 text-xs font-medium"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 lg:px-6 py-3 flex items-center justify-between gap-3 sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button className="lg:hidden p-1.5 rounded-lg border border-slate-200" onClick={() => setMobileMenu(!mobileMenu)}>
              {mobileMenu ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            <h1 className="font-bold text-slate-900 text-base lg:text-lg">
              {NAV_ITEMS.find((n) => n.id === tab)?.label}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <span className="hidden sm:inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold bg-blue-50 text-blue-800 border border-blue-200">
              SYNTHETIC DEMO MODE
            </span>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              aria-label="Language"
              className="text-xs font-semibold text-slate-700 px-2 py-1 rounded-lg bg-slate-100 border border-slate-200 uppercase"
            >
              <option value="te">TE</option>
              <option value="en">EN</option>
              <option value="hi">HI</option>
              <option value="ta">TA</option>
              <option value="kn">KN</option>
            </select>
            <button
              onClick={handleLogout}
              title="Logout"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 text-xs font-semibold transition"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Logout</span>
            </button>
          </div>
        </header>

        {mobileMenu && (
          <div className="lg:hidden bg-[#002970] text-white p-3 space-y-1">
            {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => { setTab(id); setMobileMenu(false); }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm ${tab === id ? "bg-[#00BAF2] text-[#002970] font-semibold" : "text-blue-100"}`}
              >
                <Icon className="w-4 h-4" /> {label}
              </button>
            ))}
            <div className="pt-2 mt-2 border-t border-white/10">
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-red-200 hover:bg-white/10 font-medium"
              >
                <LogOut className="w-4 h-4" /> Logout
              </button>
            </div>
          </div>
        )}

        {toast && (
          <div className="mx-4 lg:mx-6 mt-4 px-4 py-2.5 rounded-xl bg-teal-600 text-white text-sm font-medium shadow-sm">
            {toast}
          </div>
        )}

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Suspense fallback={<ViewFallback />}>
            {tab === "dashboard" && (
              <DashboardPage
                daily={daily}
                weekly={weekly}
                gigOverview={gigOverview}
                recentTxns={txns}
                openAlerts={openAlerts}
                onSimulate={handleSimulate}
                onReAnalyze={handleReAnalyze}
                simulating={simulating}
                reAnalyzing={reAnalyzing}
                onSelectTxn={setInvestigateId}
                onNavigate={setTab}
              />
            )}
            {tab === "transactions" && (
              <TransactionsPage
                userId={activeUser.user_id}
                items={txns}
                total={txnTotal}
                search={search}
                statusFilter={statusFilter}
                riskFilter={riskFilter}
                directionFilter={directionFilter}
                onSearchChange={setSearch}
                onStatusChange={setStatusFilter}
                onRiskChange={setRiskFilter}
                onDirectionChange={setDirectionFilter}
                onSelectTxn={setInvestigateId}
                onRefresh={() => loadAll(activeUser.user_id)}
              />
            )}
            {tab === "trust" && (
              <TrustCentrePage
                alerts={alerts}
                onAcknowledge={handleAcknowledge}
                onSelectTxn={setInvestigateId}
                onStartGrievance={startGrievance}
              />
            )}
            {tab === "assistant" && (
              <AssistantPage
                userId={activeUser.user_id}
                language={language}
                onLanguageChange={setLanguage}
              />
            )}
            {tab === "grievances" && (
              <GrievancePage
                userId={activeUser.user_id}
                grievances={grievances}
                transactions={txns}
                preselectedTxnId={grievanceTxnId}
                onCreated={() => loadAll(activeUser.user_id)}
              />
            )}
            {tab === "insights" && (
              <InsightsPage daily={daily} weekly={weekly} monthly={monthly} />
            )}
            {tab === "insurance" && (
              <InsurancePage userId={activeUser.user_id} />
            )}
            {tab === "settings" && (
              <SettingsPage
                userId={activeUser.user_id}
                language={language}
                onLanguageChange={setLanguage}
                onResetDemo={handleResetDemo}
                onProfileUpdated={(p: WorkerProfileData) => {
                  if (p.refreshed_token) saveToken(p.refreshed_token);
                  setActiveUser((prev) =>
                    prev
                      ? {
                          ...prev,
                          display_name: p.display_name,
                          role: p.role === "PERSON" ? "PERSON" : "GIG_WORKER",
                          worker_category: p.worker_category,
                          preferred_language: p.preferred_language,
                        }
                      : prev
                  );
                  loadAll(activeUser.user_id).catch(() => null);
                }}
              />
            )}
          </Suspense>
        </main>
      </div>

      {investigateId && (
        <Suspense fallback={null}>
          <InvestigationModal
            userId={activeUser.user_id}
            transactionId={investigateId}
            onClose={() => setInvestigateId(null)}
            onStartGrievance={startGrievance}
          />
        </Suspense>
      )}
    </div>
  );
}
