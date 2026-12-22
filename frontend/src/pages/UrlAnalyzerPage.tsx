import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Globe,
  Link2,
  Loader2,
  ShieldAlert,
} from "lucide-react";
import { RiskGauge } from "@/components/RiskGauge";
import { VerdictBadge } from "@/components/VerdictBadge";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  DemoNoticeBanner,
} from "@/components/ui/Primitives";
import { api } from "@/services/api";
import type { UrlScanResponse } from "@/types/api";

const SAMPLE_URLS = [
  "http://claim-prize-reward.xyz/win",
  "http://bit.ly/free-cash-claim-now",
  "https://bluedart.com/track",
];

export function UrlAnalyzerPage() {
  const [urlInput, setUrlInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<UrlScanResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleAnalyze = async (e?: React.FormEvent, override?: string) => {
    e?.preventDefault();
    const target = (override ?? urlInput).trim();
    if (!target) {
      setError("Please enter a URL to inspect.");
      return;
    }
    setUrlInput(target);
    setError(null);
    setLoading(true);
    try {
      const res = await api.scanUrl({ url: target });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze URL.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <DemoNoticeBanner message="Offline URL Heuristic Analyzer: Inspects format, scheme, reserved test domains, IDN/punycode, shorteners, and structure without making outbound requests. Offline checks do NOT guarantee website safety." />

      <Card>
        <CardHeader>
          <CardTitle>Inspect a Suspicious Link</CardTitle>
          <CardDescription>
            Paste any URL from an SMS, WhatsApp forward, or email to view domain details and risk
            indicators.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <form onSubmit={handleAnalyze} className="flex flex-col gap-2.5 sm:flex-row">
            <div className="relative flex-1">
              <Link2 className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#A1A1AA]" />
              <input
                type="text"
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="https://example.com or http://claim-prize-reward.xyz/win"
                className="h-10 w-full rounded-lg border border-[#27272A] bg-[#111114] pl-9 pr-3 font-mono text-xs text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
              />
            </div>
            <Button type="submit" size="lg" className="h-10" disabled={loading}>
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Analyzing...
                </>
              ) : (
                "Analyze URL"
              )}
            </Button>
          </form>

          <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#A1A1AA]">
            <span>Try sample:</span>
            {SAMPLE_URLS.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => void handleAnalyze(undefined, sample)}
                className="rounded-md border border-[#27272A] bg-[#111114] px-2 py-1 font-mono text-[11px] text-[#FAFAFA] transition-colors hover:border-[#10B981]/50 hover:text-[#10B981]"
              >
                {sample}
              </button>
            ))}
          </div>

          {error && (
            <p className="rounded-lg border border-[#EF4444]/30 bg-[#EF4444]/10 px-3 py-2 text-xs text-[#FCA5A5]">
              {error}
            </p>
          )}
        </CardContent>
      </Card>

      {!result ? (
        <Card className="flex flex-col items-center justify-center gap-2 border-dashed bg-[#111114]/60 px-6 py-16 text-center">
          <Globe className="h-6 w-6 text-[#10B981]" />
          <p className="text-sm font-medium text-[#FAFAFA]">No URL analyzed yet</p>
          <p className="max-w-md text-xs text-[#A1A1AA]">
            Enter a web address above to inspect its domain details and offline heuristic risk
            signals. Offline analysis does not verify live site reputation or guarantee safety.
          </p>
        </Card>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-4">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>URL Risk Score</CardTitle>
                <VerdictBadge verdict={result.verdict} labelOverride={result.verdict_label} />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <RiskGauge
                score={result.risk_score}
                verdict={result.verdict}
                label={result.verdict_label}
              />
              <div className="space-y-2 rounded-xl border border-[#27272A] bg-[#111114] p-4 text-xs">
                <div className="flex justify-between gap-2">
                  <span className="text-[#A1A1AA]">Scheme</span>
                  <span className="font-mono text-[#FAFAFA]">{result.scheme.toUpperCase()}</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-[#A1A1AA]">Hostname</span>
                  <span className="truncate font-mono text-[#FAFAFA]">{result.hostname}</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-[#A1A1AA]">TLD</span>
                  <span className="font-mono text-[#FAFAFA]">{result.tld}</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-[#A1A1AA]">Path</span>
                  <span className="truncate font-mono text-[#FAFAFA]">{result.path_summary}</span>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="lg:col-span-8">
            <CardHeader>
              <CardTitle>Domain Indicators &amp; Summary</CardTitle>
              <CardDescription>{result.explanation}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                {result.indicators.map((ind) => {
                  const Icon =
                    ind.status === "safe"
                      ? CheckCircle2
                      : ind.status === "warning"
                      ? AlertTriangle
                      : ShieldAlert;
                  const tone =
                    ind.status === "safe"
                      ? "border-[#10B981]/25 bg-[#10B981]/5 text-[#34D399]"
                      : ind.status === "warning"
                      ? "border-[#F59E0B]/25 bg-[#F59E0B]/5 text-[#FBBF24]"
                      : "border-[#EF4444]/25 bg-[#EF4444]/5 text-[#F87171]";
                  return (
                    <div key={ind.name} className={`rounded-xl border p-3.5 ${tone}`}>
                      <div className="flex items-center gap-2 text-xs font-semibold">
                        <Icon className="h-4 w-4 shrink-0" />
                        <span>{ind.name}</span>
                      </div>
                      <p className="mt-1.5 text-[11px] leading-relaxed text-[#FAFAFA]/85">
                        {ind.detail}
                      </p>
                    </div>
                  );
                })}
              </div>

              <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[#10B981]">
                  Safety Recommendations
                </h4>
                <ul className="mt-2.5 space-y-2">
                  {result.recommendations.map((rec) => (
                    <li key={rec} className="flex items-start gap-2 text-xs text-[#FAFAFA]">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#10B981]" />
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
