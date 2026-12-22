export type Verdict = "genuine" | "suspicious" | "high_risk";
export type Classification = "genuine" | "fraudulent" | "inconclusive";
export type Channel = "SMS" | "WhatsApp" | "Email" | "Other";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  mode: string;
  ai_model_connected: boolean;
  model_loaded: boolean;
  model_version: string | null;
  model_name: string | null;
  model_error: string | null;
  dataset_type: string;
  database_connected: boolean;
  database_error: string | null;
  timestamp: string;
}

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
}

export interface UserPreferences {
  theme: string;
  highlight_enabled: boolean;
  show_explanations: boolean;
}

export interface UserSettingsResponse {
  user: AuthUser;
  preferences: UserPreferences;
}

export interface SampleMessage {
  id: string;
  title: string;
  channel: Channel;
  expected_label: "genuine" | "fraudulent";
  sender: string;
  content: string;
}

export interface HighlightedPhrase {
  phrase: string;
  start: number;
  end: number;
  severity: "warning" | "danger";
  category: string;
  reason: string;
  source?: "model" | "rule" | "model+rule";
}

export interface ModelEvidenceItem {
  term: string;
  matched_phrase: string;
  tfidf: number;
  weight: number;
  contribution: number;
  direction: "fraudulent" | "genuine";
}

export interface RuleIndicator {
  phrase: string;
  category: string;
  severity: "warning" | "danger";
  reason: string;
}

export interface ModelInfo {
  name: string;
  version: string;
  model_type: string;
  dataset_type: string;
  dataset_version: string;
  trained_at: string;
  is_calibrated: boolean;
  label: string;
}

export interface MessageScanResponse {
  id: string;
  channel: Channel;
  message: string;
  risk_score: number;
  verdict: Verdict;
  verdict_label: string;
  classification?: Classification;
  model_probability?: number | null;
  is_uncertain?: boolean;
  category: string;
  explanation: string;
  highlighted_phrases: HighlightedPhrase[];
  model_evidence?: ModelEvidenceItem[];
  rule_indicators?: RuleIndicator[];
  recommendations: string[];
  is_demo: boolean;
  demo_notice: string;
  disclaimer?: string;
  model_info?: ModelInfo | null;
  scanned_at: string;
}

export interface UrlRiskIndicator {
  name: string;
  status: "safe" | "warning" | "danger";
  detail: string;
}

export interface UrlScanResponse {
  normalized_url: string;
  is_valid_format: boolean;
  scheme: string;
  hostname: string;
  tld: string;
  path_summary: string;
  risk_score: number;
  verdict: Verdict;
  verdict_label: string;
  indicators: UrlRiskIndicator[];
  explanation: string;
  recommendations: string[];
  is_demo: boolean;
  demo_notice: string;
  analyzed_at: string;
}

export interface RiskDistributionItem {
  label: string;
  count: number;
  color: string;
}

export interface ScamCategoryItem {
  category: string;
  count: number;
}

export interface TrendItem {
  period: string;
  genuine: number;
  suspicious: number;
  high_risk: number;
}

export interface ScanHistoryItem {
  id: string;
  timestamp: string;
  channel: Channel;
  snippet: string;
  message: string;
  risk_score: number;
  verdict: Verdict;
  classification?: Classification;
  fraud_probability?: number | null;
  model_version?: string;
  category: string;
  is_demo: boolean;
}

export interface ScanDetailResponse {
  id: string;
  timestamp: string;
  channel: Channel;
  message: string;
  category: string;
  risk_score: number;
  verdict: Verdict;
  classification: Classification;
  fraud_probability: number | null;
  model_version: string;
  explanation: string;
  highlights: HighlightedPhrase[];
  rule_indicators: RuleIndicator[];
  model_evidence: ModelEvidenceItem[];
  is_demo: boolean;
}

export interface DashboardSummary {
  total_scanned: number;
  genuine_count: number;
  suspicious_count: number;
  high_risk_count: number;
  detection_rate_percent: number;
}

export interface DashboardResponse {
  summary: DashboardSummary;
  risk_distribution: RiskDistributionItem[];
  scam_categories: ScamCategoryItem[];
  recent_activity: ScanHistoryItem[];
  is_demo: boolean;
  demo_notice: string;
}

export interface AnalyticsResponse {
  overview: DashboardSummary;
  risk_distribution: RiskDistributionItem[];
  scam_categories: ScamCategoryItem[];
  scanning_trends: TrendItem[];
  channel_breakdown: { channel: string; count: number }[];
  is_demo: boolean;
  demo_notice: string;
}

export interface ScanHistoryResponse {
  items: ScanHistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  is_demo: boolean;
  demo_notice: string;
}
