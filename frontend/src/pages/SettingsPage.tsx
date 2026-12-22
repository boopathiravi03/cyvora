import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Info, ShieldCheck } from "lucide-react";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Primitives";
import { useAuth } from "@/hooks/useAuth";
import { usePreferences } from "@/hooks/usePreferences";
import { api } from "@/services/api";
import type { HealthResponse } from "@/types/api";

export function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const {
    highlightPhrases,
    expandPhraseDetails,
    isSaving,
    setHighlightPhrases,
    setExpandPhraseDetails,
  } = usePreferences();

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  const [prefError, setPrefError] = useState<string | null>(null);

  const handleToggleHighlight = async (checked: boolean) => {
    setPrefError(null);
    try {
      await setHighlightPhrases(checked);
    } catch (err) {
      setPrefError(err instanceof Error ? err.message : "Failed to save preference.");
    }
  };

  const handleToggleDetails = async (checked: boolean) => {
    setPrefError(null);
    try {
      await setExpandPhraseDetails(checked);
    } catch (err) {
      setPrefError(err instanceof Error ? err.message : "Failed to save preference.");
    }
  };

  useEffect(() => {
    setFullName(user?.full_name ?? "");
  }, [user?.full_name]);

  useEffect(() => {
    api
      .getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaved(false);
    if (fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }
    try {
      await api.updateSettings({ full_name: fullName.trim() });
      await refreshUser();
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-2">
        {/* Profile */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Profile</CardTitle>
                <CardDescription>Stored securely in PostgreSQL for your account.</CardDescription>
              </div>
              <Badge className="border-[#10B981]/30 text-[#34D399]">
                {user?.role ?? "user"}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="set-name" className="text-xs font-medium text-[#FAFAFA]">
                  Full name
                </label>
                <input
                  id="set-name"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="h-9 w-full rounded-lg border border-[#27272A] bg-[#111114] px-3 text-xs text-[#FAFAFA] focus:border-[#10B981]/60 focus:outline-none"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="set-email" className="text-xs font-medium text-[#FAFAFA]">
                  Email address
                </label>
                <input
                  id="set-email"
                  type="email"
                  value={user?.email ?? ""}
                  disabled
                  className="h-9 w-full cursor-not-allowed rounded-lg border border-[#27272A] bg-[#09090B] px-3 text-xs text-[#A1A1AA]"
                />
              </div>
              {error && (
                <div className="flex items-center gap-1.5 text-xs text-[#FCA5A5]">
                  <AlertCircle className="h-3.5 w-3.5" />
                  {error}
                </div>
              )}
              <div className="flex items-center gap-3">
                <Button type="submit" size="sm">
                  Save profile
                </Button>
                {saved && (
                  <span className="inline-flex items-center gap-1 text-xs text-[#10B981]">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Saved to PostgreSQL
                  </span>
                )}
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Preferences */}
        <Card>
          <CardHeader>
            <CardTitle>Application Preferences</CardTitle>
            <CardDescription>
              Persisted per user via `/api/settings` in PostgreSQL.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
              <div>
                <p className="text-xs font-medium text-[#FAFAFA]">Inline phrase highlighting</p>
                <p className="mt-0.5 text-[11px] text-[#A1A1AA]">
                  Highlight suspicious urgency, prize, and OTP phrases inside message previews.
                </p>
              </div>
              <input
                type="checkbox"
                disabled={isSaving}
                checked={highlightPhrases}
                onChange={(e) => void handleToggleHighlight(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-[#10B981]"
              />
            </label>
            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
              <div>
                <p className="text-xs font-medium text-[#FAFAFA]">Show phrase reason cards</p>
                <p className="mt-0.5 text-[11px] text-[#A1A1AA]">
                  Display individual explanation cards under each highlighted phrase in scan results.
                </p>
              </div>
              <input
                type="checkbox"
                disabled={isSaving}
                checked={expandPhraseDetails}
                onChange={(e) => void handleToggleDetails(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-[#10B981]"
              />
            </label>
            {prefError && (
              <div className="flex items-center gap-1.5 text-xs text-[#FCA5A5]">
                <AlertCircle className="h-3.5 w-3.5" />
                {prefError}
              </div>
            )}
            <p className="px-1 text-[11px] text-[#71717A]">
              {isSaving
                ? "Saving preferences..."
                : "Changes sync automatically to your PostgreSQL profile."}
            </p>
          </CardContent>
        </Card>

        {/* Security & System Status */}
        <Card>
          <CardHeader>
            <CardTitle>Security &amp; Backend Status</CardTitle>
            <CardDescription>Live health check from the local FastAPI backend.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#111114] px-3.5 py-2.5">
              <span className="text-[#A1A1AA]">API Status</span>
              <span className={health ? "font-medium text-[#10B981]" : "font-medium text-[#EF4444]"}>
                {health ? "Connected" : "Unreachable"}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#111114] px-3.5 py-2.5">
              <span className="text-[#A1A1AA]">Version / Mode</span>
              <span className="font-mono text-[#FAFAFA]">
                {health ? `${health.version} (${health.mode})` : "n/a"}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#111114] px-3.5 py-2.5">
              <span className="text-[#A1A1AA]">Trained AI Model</span>
              <Badge
                className={
                  health?.model_loaded
                    ? "border-[#10B981]/30 text-[#34D399]"
                    : "border-[#EF4444]/30 text-[#F87171]"
                }
              >
                {health?.model_loaded
                  ? `${health.model_version ?? "Loaded"} (${health.dataset_type})`
                  : "Unavailable"}
              </Badge>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#111114] px-3.5 py-2.5">
              <span className="text-[#A1A1AA]">PostgreSQL Database</span>
              <Badge
                className={
                  health?.database_connected
                    ? "border-[#10B981]/30 text-[#34D399]"
                    : "border-[#EF4444]/30 text-[#F87171]"
                }
              >
                {health?.database_connected ? "Connected" : "Disconnected"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        {/* About CYVORA */}
        <Card>
          <CardHeader>
            <CardTitle>About CYVORA</CardTitle>
            <CardDescription>Think Smart. Stay Secure.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs leading-relaxed text-[#A1A1AA]">
            <div className="flex items-start gap-2.5 rounded-xl border border-[#10B981]/25 bg-[#10B981]/5 p-3.5 text-[#FAFAFA]">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" />
              <p>
                Built for Sprintathon C-I (&ldquo;The Prize Message&rdquo;) with bcrypt password
                hashing, JWT authentication, per-user PostgreSQL isolation, and TF-IDF + Logistic
                Regression detection.
              </p>
            </div>
            <div className="flex items-start gap-2.5 rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#A1A1AA]" />
              <p>
                Experimental detection model trained on synthetic English data only. Always verify
                suspicious messages through official channels.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
