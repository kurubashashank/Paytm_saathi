import { Briefcase, RefreshCw, Shield, User } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import type { WorkerProfileData } from "../types";

export function SettingsPage({
  userId,
  language,
  onLanguageChange,
  onResetDemo,
  onProfileUpdated,
}: {
  userId: string;
  language: string;
  onLanguageChange: (lang: string) => void;
  onResetDemo: () => void;
  onProfileUpdated?: (profile: WorkerProfileData) => void;
}) {
  const [profile, setProfile] = useState<WorkerProfileData | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<"PERSON" | "GIG_WORKER">("GIG_WORKER");
  const [workerCategory, setWorkerCategory] = useState("food_delivery_partner");
  const [workPlatform, setWorkPlatform] = useState("");
  const [incomeSourcesText, setIncomeSourcesText] = useState("");
  const [typicalDaily, setTypicalDaily] = useState("1500");
  const [activeHours, setActiveHours] = useState("08:00-22:00");
  const [briefingEnabled, setBriefingEnabled] = useState(true);
  const [briefingTime, setBriefingTime] = useState("20:00");
  const [consentCsv, setConsentCsv] = useState(true);
  const [consentOcr, setConsentOcr] = useState(true);

  const [voiceInfo, setVoiceInfo] = useState<{
    sarvam_configured: boolean;
    groq_configured: boolean;
    groq_model: string | null;
    provider: string;
    stt_model: string;
    tts_model: string;
    tts_speaker: string;
    message: string;
  } | null>(null);
  const [logs, setLogs] = useState<{ id: number; action: string; entity_type: string; entity_id: string; actor_type: string; created_at: string }[]>([]);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getWorkerProfile(userId)
      .then((p) => {
        setProfile(p);
        setDisplayName(p.display_name);
        setRole(p.role === "PERSON" ? "PERSON" : "GIG_WORKER");
        setWorkerCategory(p.worker_category);
        setWorkPlatform(p.work_platform || "");
        setIncomeSourcesText((p.income_sources || []).join(", "));
        setTypicalDaily(String(p.typical_daily_income || 0));
        setActiveHours(p.active_hours || "08:00-22:00");
        setBriefingEnabled(p.briefing_enabled);
        setBriefingTime(p.briefing_time_ist || "20:00");
        setConsentCsv(p.consent_csv_upload);
        setConsentOcr(p.consent_screenshot_ocr);
      })
      .catch(() => null);
    api.getLanguages(userId).then((r) => setVoiceInfo(r.voice)).catch(() => null);
    api.getAuditLogs(userId).then((r) => setLogs(r.logs)).catch(() => null);
  }, [userId]);

  const handleRoleSwitch = (nextRole: "PERSON" | "GIG_WORKER") => {
    setRole(nextRole);
    if (nextRole === "PERSON") {
      setWorkerCategory("personal_user");
    } else if (workerCategory === "personal_user") {
      setWorkerCategory("food_delivery_partner");
    }
  };

  const saveProfile = async () => {
    setSaving(true);
    setErrorMsg(null);
    setSavedMsg(null);
    try {
      const updated = await api.updateWorkerProfile(userId, {
        display_name: displayName,
        role,
        worker_category: role === "PERSON" ? "personal_user" : workerCategory,
        work_platform: workPlatform,
        income_sources: incomeSourcesText.split(",").map((s) => s.trim()).filter(Boolean),
        preferred_language: language,
        typical_daily_income: Number(typicalDaily) || 0,
        active_hours: activeHours,
        briefing_enabled: briefingEnabled,
        briefing_time_ist: briefingTime,
        briefing_language: language,
        consent_csv_upload: consentCsv,
        consent_screenshot_ocr: consentOcr,
      });
      setProfile(updated);
      setRole(updated.role === "PERSON" ? "PERSON" : "GIG_WORKER");
      setWorkerCategory(updated.worker_category);
      onProfileUpdated?.(updated);
      setSavedMsg(
        `Saved! Account type is now ${updated.role === "PERSON" ? "Normal / Personal User" : "Gig Worker"}.`
      );
      api.getAuditLogs(userId).then((r) => setLogs(r.logs)).catch(() => null);
      setTimeout(() => setSavedMsg(null), 4000);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  const isPersonal = role === "PERSON";

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Account & Profile Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h3 className="font-bold text-slate-900 flex items-center gap-2">
            {isPersonal ? <User className="w-4 h-4 text-[#002970]" /> : <Briefcase className="w-4 h-4 text-[#002970]" />}
            {isPersonal ? "Personal User Profile & Preferences" : "Gig Worker Profile & Preferences"}
          </h3>
          {profile && (
            <span className="text-[11px] px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200 font-medium">
              {profile.role === "PERSON" ? "Personal User" : "Gig Worker"} · {profile.mobile_masked || profile.user_id}
            </span>
          )}
        </div>

        {/* Account Type Switcher: Gig Worker <-> Normal User */}
        <div className="rounded-xl bg-[#F4F7FB] border border-slate-200 p-4 space-y-2.5">
          <div>
            <div className="text-xs font-bold text-[#002970] uppercase tracking-wider">Account Type</div>
            <div className="text-xs text-slate-600 mt-0.5">
              Choose whether this account is a <strong>Gig Worker</strong> or a <strong>Normal / Personal User</strong>. Changes take effect immediately when you save.
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => handleRoleSwitch("PERSON")}
              className={`flex items-center gap-3 p-3 rounded-xl border text-left transition ${
                isPersonal
                  ? "bg-[#002970] text-white border-[#002970] shadow-sm"
                  : "bg-white text-slate-700 border-slate-300 hover:border-[#00BAF2]"
              }`}
            >
              <User className={`w-5 h-5 shrink-0 ${isPersonal ? "text-[#00BAF2]" : "text-slate-500"}`} />
              <div>
                <div className="text-sm font-bold">Normal / Personal User</div>
                <div className={`text-[11px] ${isPersonal ? "text-blue-100" : "text-slate-500"}`}>
                  Salaried, household &amp; personal banking
                </div>
              </div>
            </button>
            <button
              type="button"
              onClick={() => handleRoleSwitch("GIG_WORKER")}
              className={`flex items-center gap-3 p-3 rounded-xl border text-left transition ${
                !isPersonal
                  ? "bg-[#002970] text-white border-[#002970] shadow-sm"
                  : "bg-white text-slate-700 border-slate-300 hover:border-[#00BAF2]"
              }`}
            >
              <Briefcase className={`w-5 h-5 shrink-0 ${!isPersonal ? "text-[#00BAF2]" : "text-slate-500"}`} />
              <div>
                <div className="text-sm font-bold">Gig Worker</div>
                <div className={`text-[11px] ${!isPersonal ? "text-blue-100" : "text-slate-500"}`}>
                  Delivery, cab/auto driver, freelancer
                </div>
              </div>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              {isPersonal ? "Full Name" : "Worker Name"}
            </label>
            <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300" />
          </div>
          {!isPersonal && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Worker Category</label>
              <select value={workerCategory} onChange={(e) => setWorkerCategory(e.target.value)} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
                <option value="food_delivery_partner">Delivery Partner</option>
                <option value="cab_driver">Cab Driver</option>
                <option value="auto_driver">Auto Driver</option>
                <option value="cab_auto_driver">Cab / Auto Driver</option>
                <option value="freelancer">Freelancer</option>
                <option value="independent_service_provider">Independent Service Provider</option>
                <option value="other">Other</option>
              </select>
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              {isPersonal ? "Primary Occupation / Banking" : "Work Platform(s)"}
            </label>
            <input value={workPlatform} onChange={(e) => setWorkPlatform(e.target.value)} placeholder={isPersonal ? "e.g., Personal Banking / Salaried" : "e.g., Swiggy, Zomato, Uber"} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Income Sources (comma-separated)</label>
            <input value={incomeSourcesText} onChange={(e) => setIncomeSourcesText(e.target.value)} placeholder="Delivery Payouts, Customer Tips" className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Typical Daily Income Baseline (₹)</label>
            <input type="number" value={typicalDaily} onChange={(e) => setTypicalDaily(e.target.value)} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Active Shift Hours (IST)</label>
            <input value={activeHours} onChange={(e) => setActiveHours(e.target.value)} placeholder="08:00-22:00" className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Preferred Language</label>
            <select value={language} onChange={(e) => onLanguageChange(e.target.value)} className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white">
              <option value="te">తెలుగు (Telugu)</option>
              <option value="en">English</option>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="ta">தமிழ் (Tamil)</option>
              <option value="kn">ಕನ್ನಡ (Kannada)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Daily Briefing Time (IST)</label>
            <input value={briefingTime} onChange={(e) => setBriefingTime(e.target.value)} placeholder="20:00" className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300" />
          </div>
        </div>

        <div className="space-y-2 pt-1">
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={briefingEnabled} onChange={(e) => setBriefingEnabled(e.target.checked)} />
            Enable daily financial briefing
          </label>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={consentCsv} onChange={(e) => setConsentCsv(e.target.checked)} />
            Allow CSV statement uploads (marked USER_PROVIDED)
          </label>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={consentOcr} onChange={(e) => setConsentOcr(e.target.checked)} />
            Allow payment screenshot OCR evidence uploads (never proof of settlement)
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={saveProfile}
            disabled={saving}
            className="px-4 py-2 rounded-lg bg-[#002970] hover:bg-[#0A3A82] disabled:opacity-60 text-white text-sm font-medium"
          >
            {saving ? "Saving..." : isPersonal ? "Save Account Settings" : "Save Worker Profile"}
          </button>
          {savedMsg && <span className="text-xs text-emerald-700 font-medium">{savedMsg}</span>}
          {errorMsg && <span className="text-xs text-red-700 font-medium">{errorMsg}</span>}
        </div>
      </div>

      {/* Voice & Data Status */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <h3 className="font-bold text-slate-900 flex items-center gap-2">
          <Shield className="w-4 h-4 text-[#002970]" /> Voice &amp; AI Provider Status
        </h3>
        <div className="text-sm text-slate-700 bg-slate-50 rounded-lg p-3 border border-slate-200 space-y-1">
          <div><strong>Voice Provider:</strong> {voiceInfo?.provider || "Checking..."} ({voiceInfo?.stt_model} / {voiceInfo?.tts_model} · speaker: {voiceInfo?.tts_speaker})</div>
          <div><strong>Groq LLM:</strong> {voiceInfo?.groq_configured ? `Connected (${voiceInfo.groq_model})` : "Not configured"}</div>
          <div className="text-xs text-slate-600">{voiceInfo?.message}</div>
        </div>
        <button
          onClick={onResetDemo}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 text-slate-800 text-sm font-medium hover:bg-slate-50"
        >
          <RefreshCw className="w-4 h-4" /> Reset Demo Dataset (WK0001 Clean State)
        </button>
      </div>

      {/* Audit Trail */}
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="font-bold text-slate-900 mb-3">Recent Audit Trail</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="text-left px-3 py-2">Time</th>
                <th className="text-left px-3 py-2">Actor</th>
                <th className="text-left px-3 py-2">Action</th>
                <th className="text-left px-3 py-2">Entity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="px-3 py-2 text-slate-500">{new Date(l.created_at).toLocaleString("en-IN")}</td>
                  <td className="px-3 py-2 font-medium">{l.actor_type}</td>
                  <td className="px-3 py-2 font-mono text-[#002970]">{l.action}</td>
                  <td className="px-3 py-2 text-slate-600">{l.entity_type} · {l.entity_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
