import { Briefcase, CheckCircle2, KeyRound, Lock, Mail, Phone, ShieldAlert, ShieldCheck, User } from "lucide-react";
import { useState } from "react";
import { api, type AuthSession } from "../api";

interface Props {
  language: string;
  onLanguageChange: (lang: string) => void;
  onAuthenticated: (session: AuthSession) => void;
}

export function LoginPage({ language, onLanguageChange, onAuthenticated }: Props) {
  const [role, setRole] = useState<"PERSON" | "GIG_WORKER">("GIG_WORKER");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [displayName, setDisplayName] = useState("");
  const [mobile, setMobile] = useState("");
  const [email, setEmail] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [pin, setPin] = useState("");
  const [workerCategory, setWorkerCategory] = useState("food_delivery_partner");
  const [ackPermanent, setAckPermanent] = useState(false);

  const [sendingOtp, setSendingOtp] = useState(false);
  const [otpSentMsg, setOtpSentMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isGmail = email.trim().toLowerCase().endsWith("@gmail.com");

  const handleSendOtp = async () => {
    setError(null);
    setOtpSentMsg(null);
    const cleaned = email.trim().toLowerCase();
    if (!cleaned.endsWith("@gmail.com")) {
      setError("Email must end with @gmail.com to receive the verification code.");
      return;
    }
    setSendingOtp(true);
    try {
      const res = await api.authSendOtp({ role, email: cleaned });
      setOtpSentMsg(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send verification code.");
    } finally {
      setSendingOtp(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!isGmail) {
      setError("Email must end with @gmail.com.");
      return;
    }
    if (!/^\d{6}$/.test(otpCode)) {
      setError("Enter the 6-digit verification code sent to your Gmail.");
      return;
    }
    if (!/^\d{4}$/.test(pin)) {
      setError("Enter a valid 4-digit Paytm Saathi App Safety PIN.");
      return;
    }
    if (mode === "register" && !ackPermanent) {
      setError("Please confirm you understand your 4-digit Saathi Safety PIN cannot be changed once set.");
      return;
    }

    setLoading(true);
    try {
      const session =
        mode === "register"
          ? await api.authRegister({
              role,
              display_name: displayName,
              mobile_number: mobile,
              email: email.trim().toLowerCase(),
              safety_pin: pin,
              otp_code: otpCode,
              preferred_language: language,
              worker_category: workerCategory,
              pin_acknowledged_permanent: ackPermanent,
            })
          : await api.authLogin({
              role,
              mobile_number: mobile,
              email: email.trim().toLowerCase(),
              safety_pin: pin,
              otp_code: otpCode,
            });

      onAuthenticated(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#002970] via-[#0A3A82] to-[#0D9488] flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full p-7 space-y-5">
        {/* Brand */}
        <div className="text-center space-y-1.5">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-[#002970] text-[#00BAF2] shadow-md">
            <ShieldCheck className="w-7 h-7" />
          </div>
          <h1 className="text-2xl font-extrabold text-[#002970]">Paytm Saathi</h1>
          <p className="text-xs text-slate-600">
            Secure sign-in for Personal Users &amp; Gig Workers
          </p>
        </div>

        {/* Separate Role Selector */}
        <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-slate-100 border border-slate-200">
          <button
            type="button"
            onClick={() => { setRole("GIG_WORKER"); setError(null); setOtpSentMsg(null); }}
            className={`flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-semibold transition ${
              role === "GIG_WORKER" ? "bg-[#002970] text-white shadow-sm" : "text-slate-600 hover:bg-white/70"
            }`}
          >
            <Briefcase className="w-3.5 h-3.5" /> Gig Worker
          </button>
          <button
            type="button"
            onClick={() => { setRole("PERSON"); setError(null); setOtpSentMsg(null); }}
            className={`flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-semibold transition ${
              role === "PERSON" ? "bg-[#002970] text-white shadow-sm" : "text-slate-600 hover:bg-white/70"
            }`}
          >
            <User className="w-3.5 h-3.5" /> Personal User
          </button>
        </div>

        {/* Login / Register Toggle */}
        <div className="flex border-b border-slate-200 text-sm">
          <button
            type="button"
            onClick={() => { setMode("login"); setError(null); }}
            className={`flex-1 pb-2.5 font-semibold border-b-2 transition ${
              mode === "login" ? "border-[#00BAF2] text-[#002970]" : "border-transparent text-slate-400"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => { setMode("register"); setError(null); }}
            className={`flex-1 pb-2.5 font-semibold border-b-2 transition ${
              mode === "register" ? "border-[#00BAF2] text-[#002970]" : "border-transparent text-slate-400"
            }`}
          >
            Create Account
          </button>
        </div>

        {/* Safety Notice */}
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex gap-2.5 text-[11px] text-amber-900">
          <ShieldAlert className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <span>
            <strong>Saathi App PIN Only:</strong> Set a permanent 4-digit PIN strictly for this app.{" "}
            <strong>DO NOT use your UPI PIN, ATM PIN, or bank password.</strong> Once set, this PIN cannot be changed.
          </span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "register" && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                required
                placeholder={role === "GIG_WORKER" ? "e.g., Ravi Kumar" : "e.g., Ananya Sharma"}
                className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Mobile Number</label>
            <div className="relative">
              <Phone className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="tel"
                inputMode="numeric"
                maxLength={10}
                value={mobile}
                onChange={(e) => setMobile(e.target.value.replace(/\D/g, "").slice(0, 10))}
                required
                placeholder="10-digit mobile number"
                className="w-full pl-9 pr-3 py-2.5 text-sm rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
              />
            </div>
          </div>

          {/* Email (@gmail.com required) + Send Verification Code (on BOTH Sign In & Create Account) */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Gmail Address <span className="text-[#002970]">(must end with @gmail.com)</span>
            </label>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => { setEmail(e.target.value); setOtpSentMsg(null); }}
                  required
                  placeholder="yourname@gmail.com"
                  className="w-full pl-9 pr-3 py-2.5 text-sm rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
                />
              </div>
              <button
                type="button"
                onClick={handleSendOtp}
                disabled={sendingOtp || !isGmail}
                className="shrink-0 px-3 py-2 rounded-xl bg-[#00BAF2] hover:bg-[#00a6da] text-[#002970] text-xs font-bold transition disabled:opacity-50"
              >
                {sendingOtp ? "Sending..." : "Send Code"}
              </button>
            </div>
            {email && !isGmail && (
              <p className="text-[11px] text-red-600 mt-1">Email must end with @gmail.com.</p>
            )}
            {otpSentMsg && (
              <p className="text-[11px] text-emerald-700 mt-1 flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> {otpSentMsg}
              </p>
            )}
          </div>

          {/* 6-Digit Email Verification Code */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">6-Digit Email Verification Code</label>
            <div className="relative">
              <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                required
                placeholder="Enter 6-digit code from Gmail"
                className="w-full pl-9 pr-3 py-2.5 text-sm tracking-[0.25em] font-semibold rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
              />
            </div>
          </div>

          {mode === "register" && (
            <>
              {role === "GIG_WORKER" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Work Category</label>
                  <select
                    value={workerCategory}
                    onChange={(e) => setWorkerCategory(e.target.value)}
                    className="w-full px-3 py-2.5 text-sm rounded-xl border border-slate-300 bg-white"
                  >
                    <option value="food_delivery_partner">Food Delivery Partner</option>
                    <option value="cab_auto_driver">Cab / Auto Driver</option>
                    <option value="independent_service_provider">Independent Service Provider</option>
                    <option value="freelance_platform_worker">Freelance / Platform Worker</option>
                  </select>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Preferred Language</label>
                <select
                  value={language}
                  onChange={(e) => onLanguageChange(e.target.value)}
                  className="w-full px-3 py-2.5 text-sm rounded-xl border border-slate-300 bg-white"
                >
                  <option value="te">తెలుగు (Telugu + English)</option>
                  <option value="en">English</option>
                  <option value="hi">हिन्दी (Hindi)</option>
                  <option value="ta">தமிழ் (Tamil)</option>
                  <option value="kn">ಕನ್ನಡ (Kannada)</option>
                </select>
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              4-Digit Saathi App Safety PIN {mode === "register" && <span className="text-red-600">(Permanent · Cannot Change)</span>}
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="password"
                inputMode="numeric"
                maxLength={4}
                value={pin}
                onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 4))}
                required
                placeholder="••••"
                className="w-full pl-9 pr-3 py-2.5 text-sm tracking-[0.4em] font-bold rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
              />
            </div>
          </div>

          {mode === "register" && (
            <label className="flex items-start gap-2 text-[11px] text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={ackPermanent}
                onChange={(e) => setAckPermanent(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I understand this 4-digit Saathi App Safety PIN is <strong>permanent and cannot be changed</strong>, and it is NOT my UPI PIN.
              </span>
            </label>
          )}

          {error && (
            <div className="px-3 py-2 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-[#002970] hover:bg-[#0A3A82] text-white font-semibold text-sm transition disabled:opacity-60"
          >
            {loading
              ? "Verifying..."
              : mode === "register"
              ? `Verify & Create ${role === "GIG_WORKER" ? "Gig Worker" : "Personal"} Account`
              : `Verify & Sign In as ${role === "GIG_WORKER" ? "Gig Worker" : "Personal User"}`}
          </button>
        </form>

        <div className="text-center text-[11px] text-slate-500 pt-1">
          A 6-digit verification code is sent only to valid <strong>@gmail.com</strong> addresses.
        </div>
      </div>
    </div>
  );
}
