export interface DemoUser {
  user_id: string;
  display_name: string;
  preferred_language: string;
  worker_category: string;
  city: string;
  state: string;
  typical_daily_income: number;
  average_transaction_amount: number;
  active_hours: string;
  data_provenance: string;
}

export interface RiskReason {
  code: string;
  label: string;
  points: number;
  detail: string;
}

export interface Transaction {
  transaction_id: string;
  user_id: string | null;
  amount: string | number;
  currency: string | null;
  transaction_type: string;
  transaction_direction: string | null;
  transaction_status: string;
  merchant_category: string | null;
  sender_id: string | null;
  recipient_id: string | null;
  recipient_type: string | null;
  payment_channel: string | null;
  transaction_timestamp: string | null;
  reference_number: string | null;
  note: string | null;
  source_dataset: string;
  source_record_id: string;
  source_type: string;
  verification_level: string;
  status_source: string;
  data_quality: string;
  scenario_type: string | null;
  risk_score: string | number;
  risk_level: string;
  risk_reasons: RiskReason[] | null;
}

export interface AlertItem {
  alert_id: string;
  transaction_id: string;
  user_id: string;
  risk_score: string | number;
  risk_level: string;
  title: string;
  summary: string;
  reasons_json: RiskReason[];
  recommended_action: string;
  status: string;
  user_note: string | null;
  model_version: string;
  acknowledged_at: string | null;
  created_at: string;
  transaction: Transaction | null;
}

export interface AnalyticsSummary {
  user_id: string;
  start_date: string;
  end_date: string;
  total_income: number;
  total_expense: number;
  net_recorded_activity: number;
  total_transactions: number;
  incoming_transactions: number;
  outgoing_transactions: number;
  pending_transactions: number;
  failed_transactions: number;
  reversed_transactions: number;
  requiring_attention_count: number;
  high_priority_count: number;
  open_alerts_total: number;
  open_grievances_total: number;
  status_distribution: Record<string, number>;
  spending_by_category: { category: string; amount: number }[];
  daily_series: { date: string; income: number; expense: number; count: number }[];
  daily_briefing: string;
  balance_disclaimer: string;
  data_provenance_note: string;
}

export interface AssistantSource {
  type: string;
  id: string;
  verification_level?: string;
  label?: string;
}

export interface AssistantResponse {
  session_id: string;
  intent: string;
  detected_language: string;
  response_language: string;
  response_text: string;
  data: Record<string, unknown>;
  sources: AssistantSource[];
  requires_confirmation: boolean;
  agent_trace: string[];
  orchestrator: string;
}

export interface GrievanceEvidence {
  id: number;
  evidence_type: string;
  reference_id: string | null;
  description: string;
  verification_level: string;
  created_at: string;
}

export interface Grievance {
  case_id: string;
  user_id: string;
  transaction_id: string | null;
  category: string;
  user_statement: string;
  complaint_draft: string;
  policy_guidance: string;
  next_steps_json: string[];
  status: string;
  submitted_externally: boolean;
  created_at: string;
  updated_at: string;
  evidence_items: GrievanceEvidence[];
}

export interface GigOverview {
  anchor_date: string;
  today: { earnings: number; expenses: number; net_cash_flow: number; transactions: number };
  weekly: {
    earnings: number;
    expenses: number;
    net_cash_flow: number;
    transactions: number;
    fuel_expense: number;
    food_expense: number;
    other_work_expenses: number;
    total_work_related_expense: number;
  };
  monthly: {
    earnings: number;
    expenses: number;
    net_cash_flow: number;
    transactions: number;
    fuel_expense: number;
    food_expense: number;
    other_work_expenses: number;
    total_work_related_expense: number;
    delivery_income: number;
    confirmed_work_income: number;
    unverified_income: number;
  };
  comparisons: {
    week_over_week: {
      current_earnings: number;
      previous_earnings: number;
      earnings_change_pct: number | null;
      current_expenses: number;
      previous_expenses: number;
      expenses_change_pct: number | null;
    };
    month_over_month: {
      current_earnings: number;
      previous_earnings: number;
      earnings_change_pct: number | null;
      current_expenses: number;
      previous_expenses: number;
      expenses_change_pct: number | null;
    };
  };
  insights: {
    average_daily_earnings: number;
    active_earning_days_30d: number;
    highest_earning_day: { date: string; amount: number };
    baseline_daily_income: number;
    today_income_deviation_pct: number | null;
  };
  income_source_breakdown: { source: string; amount: number; verified_work_source: boolean }[];
  pending_payouts: { count: number; total_amount: number; pending_credits_amount: number };
  daily_briefing_en: string;
  daily_briefing_te: string;
  profit_disclaimer: string;
  open_alerts_total: number;
}

export interface WorkerProfileData {
  user_id: string;
  display_name: string;
  role: string;
  mobile_masked: string | null;
  email: string | null;
  worker_category: string;
  work_platform: string;
  income_sources: string[];
  preferred_language: string;
  city: string;
  state: string;
  typical_daily_income: number;
  average_transaction_amount: number;
  active_hours: string;
  usual_payment_channels: string[];
  data_provenance: string;
  briefing_enabled: boolean;
  briefing_time_ist: string;
  briefing_language: string;
  alerts_enabled: boolean;
  voice_enabled: boolean;
  consent_csv_upload: boolean;
  consent_screenshot_ocr: boolean;
  refreshed_token?: string;
}

export interface InsuranceRecommendation {
  id: string;
  category: string;
  product_reference: string;
  fit_level: "ESSENTIAL_FIRST" | "HIGH_FIT" | "RECOMMENDED" | "OPTIONAL_WHEN_SURPLUS_ALLOWS" | "OPTIONAL_LATER" | string;
  indicative_annual_premium: number;
  indicative_monthly_cost: number;
  coverage_summary: string;
  why_it_fits_you: string;
  eligibility_note: string;
  official_source: string;
  fits_affordability_budget: boolean;
}

export interface InsuranceRegulatoryItem {
  authority: string;
  principle: string;
  detail: string;
}

export interface InsuranceResponse {
  user_id: string;
  display_name: string;
  worker_category: string;
  financial_basis: {
    monthly_earnings: number;
    monthly_expenses: number;
    recorded_net_cash_flow: number;
    monthly_fuel_expense: number;
    monthly_work_related_expense: number;
    effective_monthly_savings: number;
    savings_source: "USER_ENTERED_SAVINGS" | "RECORDED_NET_CASH_FLOW" | string;
    conservative_monthly_insurance_budget_5pct: number;
    conservative_annual_insurance_budget_5pct: number;
    tight_cash_flow: boolean;
  };
  inputs_used: {
    age: number | null;
    has_dependents: boolean;
    monthly_savings_override: number | null;
  };
  recommendations: InsuranceRecommendation[];
  regulatory_checklist: InsuranceRegulatoryItem[];
  disclaimer: string;
}
