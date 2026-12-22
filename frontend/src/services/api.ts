import type {
  AnalyticsResponse,
  AuthUser,
  Channel,
  DashboardResponse,
  HealthResponse,
  MessageScanResponse,
  SampleMessage,
  ScanDetailResponse,
  ScanHistoryResponse,
  TokenResponse,
  UrlScanResponse,
  UserSettingsResponse,
  Verdict,
} from "@/types/api";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || "http://localhost:8000/api";

const TOKEN_STORAGE_KEY = "cyvora_access_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors
  }
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options?: RequestInit,
  opts?: { auth?: boolean }
): Promise<T> {
  const url = `${API_BASE}${path}`;
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options?.headers as Record<string, string> | undefined),
  };
  if ((opts?.auth ?? true) && token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError(
      "Unable to reach the CYVORA API. Make sure the FastAPI backend is running on port 8000.",
      0
    );
  }

  if (response.status === 401 && (opts?.auth ?? true) && !path.startsWith("/auth/login")) {
    setStoredToken(null);
    window.dispatchEvent(new Event("cyvora:unauthorized"));
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string | { msg?: string }[] };
      if (typeof errBody.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody.detail) && errBody.detail[0]?.msg) {
        detail = errBody.detail[0].msg;
      }
    } catch {
      // Keep default status message
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  getHealth: () => request<HealthResponse>("/health", undefined, { auth: false }),
  getSamples: () => request<SampleMessage[]>("/samples", undefined, { auth: false }),

  register: (payload: { full_name: string; email: string; password: string }) =>
    request<TokenResponse>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),
  login: (payload: { email: string; password: string }) =>
    request<TokenResponse>(
      "/auth/login",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),
  me: () => request<AuthUser>("/auth/me"),
  logout: () => request<{ message: string }>("/auth/logout", { method: "POST" }),

  getDashboard: () => request<DashboardResponse>("/dashboard"),
  getAnalytics: () => request<AnalyticsResponse>("/analytics"),
  getSettings: () => request<UserSettingsResponse>("/settings"),
  updateSettings: (payload: {
    full_name?: string;
    theme?: string;
    highlight_enabled?: boolean;
    show_explanations?: boolean;
  }) =>
    request<UserSettingsResponse>("/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  getHistory: (params?: {
    search?: string;
    verdict?: Verdict | "";
    channel?: Channel | "";
    page?: number;
    page_size?: number;
  }) => {
    const query = new URLSearchParams();
    if (params?.search?.trim()) query.set("search", params.search.trim());
    if (params?.verdict) query.set("verdict", params.verdict);
    if (params?.channel) query.set("channel", params.channel);
    if (params?.page) query.set("page", String(params.page));
    if (params?.page_size) query.set("page_size", String(params.page_size));
    const qs = query.toString();
    return request<ScanHistoryResponse>(`/scan/history${qs ? `?${qs}` : ""}`);
  },
  getScanDetail: (scanId: string) =>
    request<ScanDetailResponse>(`/scan/history/${encodeURIComponent(scanId)}`),

  scanMessage: (payload: { message: string; channel: Channel; sender?: string }) =>
    request<MessageScanResponse>("/scan/message", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  scanUrl: (payload: { url: string }) =>
    request<UrlScanResponse>(
      "/scan/url",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      { auth: false }
    ),
};
