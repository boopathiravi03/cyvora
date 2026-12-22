import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardPaste,
  Cpu,
  Info,
  Loader2,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import { HighlightedMessage } from "@/components/HighlightedMessage";
import { RiskGauge } from "@/components/RiskGauge";
import { VerdictBadge } from "@/components/VerdictBadge";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Primitives";
import { usePreferences } from "@/hooks/usePreferences";
import { api } from "@/services/api";
import type { Channel, HealthResponse, MessageScanResponse, SampleMessage } from "@/types/api";

const CHANNELS: Channel[] = ["SMS", "WhatsApp", "Email", "Other"];

const EXPERIMENTAL_DISCLAIMER =
  "CYVORA is an experimental detection assistant. Its predictions may be incorrect. Verify suspicious messages through official channels.";

export function MessageScannerPage() {
  const location = useLocation();
  const { highlightPhrases, expandPhraseDetails } = usePreferences();
  const navState = (location.state as { prefill?: string } | null) ?? null;

  const [message, setMessage] = useState(navState?.prefill ?? "");
  const [channel, setChannel] = useState<Channel>("SMS");
  const [samples, setSamples] = useState<SampleMessage[]>([]);
  const [sampleFilter, setSampleFilter] = useState<"all" | "genuine" | "fraudulent">("all");
  const [loadingSamples, setLoadingSamples] = useState(true);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<MessageScanResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (navState?.prefill) {
      setMessage(navState.prefill);
      setResult(null);
      setError(null);
    }
  }, [location.key, navState?.prefill]);

  useEffect(() => {
    let active = true;
    api
      .getHealth()
      .then((h) => {
        if (active) setHealth(h);
      })
      .catch(() => {
        if (active) setHealth(null);
      });
    api
      .getSamples()
      .then((list) => {
        if (active) setSamples(list);
      })
      .catch(() => {
        // Non-blocking; user can still paste their own message
      })
      .finally(() => {
        if (active) setLoadingSamples(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleScan = async () => {
    if (!message.trim()) {
      setError("Please paste or select a message before scanning.");
      return;
    }
    setError(null);
    setScanning(true);
    try {
      const scanRes = await api.scanMessage({ message: message.trim(), channel });
      setResult(scanRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to scan message.");
      setResult(null);
    } finally {
      setScanning(false);
    }
  };

  const handlePaste = async () => {
    try {
      const clip = await navigator.clipboard.readText();
      if (clip) {
        setMessage(clip);
        setError(null);
      }
    } catch {
      setError("Clipboard permission was blocked. Please paste directly with Ctrl+V.");
    }
  };

  const handleClear = () => {
    setMessage("");
    setResult(null);
    setError(null);
  };

  const handleUseSample = (sample: SampleMessage) => {
    setMessage(sample.content);
    setChannel(sample.channel);
    setResult(null);
    setError(null);
  };

  const filteredSamples = samples.filter((s) =>
    sampleFilter === "all" ? true : s.expected_label === sampleFilter
  );

  const modelLoaded = health?.model_loaded ?? health?.ai_model_connected ?? false;
  const probPercent =
    result?.model_probability !== undefined && result?.model_probability !== null
      ? `${(result.model_probability * 100).toFixed(1)}%`
      : null;

  return (
    <div className="space-y-5">
      {/* AI Model Status Bar */}
      <div className="flex flex-col gap-2 rounded-xl border border-[#27272A] bg-[#111114] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${
              modelLoaded
                ? "border-[#10B981]/35 bg-[#10B981]/10 text-[#34D399]"
                : "border-[#EF4444]/35 bg-[#EF4444]/10 text-[#F87171]"
            }`}
          >
            <Cpu className="h-3.5 w-3.5" />
            AI MODEL – SYNTHETIC DATA TRAINED
          </span>
          <span className="text-xs text-[#A1A1AA]">
            {health === null
              ? "Backend unreachable — start FastAPI on port 8000."
              : modelLoaded
              ? `Loaded: ${health.model_version ?? "TF-IDF + Logistic Regression"} (${health.dataset_type})`
              : health.model_error ?? "Model unavailable — run training pipeline."}
          </span>
        </div>
        <Badge className={modelLoaded ? "border-[#10B981]/30 text-[#34D399]" : "border-[#EF4444]/30 text-[#F87171]"}>
          {modelLoaded ? "Model Online" : "Offline"}
        </Badge>
      </div>

      {/* Experimental Disclaimer */}
      <div className="flex items-start gap-2.5 rounded-lg border border-[#F59E0B]/25 bg-[#F59E0B]/5 px-3.5 py-2.5 text-xs text-[#FCD34D]">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#F59E0B]" />
        <span className="leading-relaxed">{EXPERIMENTAL_DISCLAIMER}</span>
      </div>

      <div className="grid gap-5 xl:grid-cols-12">
        {/* Left: Input panel */}
        <Card className="xl:col-span-5">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Message Input</CardTitle>
                <CardDescription>
                  Paste an SMS, WhatsApp forward, or email text to analyze.
                </CardDescription>
              </div>
              <div className="flex items-center gap-1 rounded-lg border border-[#27272A] bg-[#111114] p-1">
                {CHANNELS.map((ch) => (
                  <button
                    key={ch}
                    type="button"
                    onClick={() => setChannel(ch)}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
                      channel === ch
                        ? "bg-[#10B981]/15 text-[#10B981]"
                        : "text-[#A1A1AA] hover:text-[#FAFAFA]"
                    }`}
                  >
                    {ch}
                  </button>
                ))}
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              rows={10}
              placeholder="Paste a suspicious message here — for example, a prize announcement, bank KYC alert, job offer, or courier fee notice..."
              className="w-full resize-none rounded-lg border border-[#27272A] bg-[#111114] p-3.5 text-sm leading-relaxed text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Button variant="secondary" size="sm" onClick={handlePaste}>
                  <ClipboardPaste className="h-3.5 w-3.5" />
                  Paste
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleClear}
                  disabled={!message && !result}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear
                </Button>
              </div>
              <Button onClick={handleScan} disabled={scanning}>
                {scanning ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <ShieldAlert className="h-4 w-4" />
                    Scan Message
                  </>
                )}
              </Button>
            </div>
            {error && (
              <p className="rounded-lg border border-[#EF4444]/30 bg-[#EF4444]/10 px-3 py-2 text-xs text-[#FCA5A5]">
                {error}
              </p>
            )}
          </CardContent>
        </Card>

        {/* Right: Results panel */}
        <Card className="xl:col-span-7">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>AI Analysis Results</CardTitle>
                <CardDescription>
                  TF-IDF + Logistic Regression score, evidence, and supplementary rule indicators
                </CardDescription>
              </div>
              {result && (
                <VerdictBadge verdict={result.verdict} labelOverride={result.verdict_label} />
              )}
            </div>
          </CardHeader>
          <CardContent>
            {scanning ? (
              <div className="flex flex-col items-center justify-center gap-3 py-20 text-sm text-[#A1A1AA]">
                <Loader2 className="h-6 w-6 animate-spin text-[#10B981]" />
                <p>Running TF-IDF + Logistic Regression inference...</p>
              </div>
            ) : !result ? (
              <div className="flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-[#27272A] bg-[#111114]/60 px-6 py-20 text-center">
                <Sparkles className="h-6 w-6 text-[#10B981]" />
                <p className="text-sm font-medium text-[#FAFAFA]">Ready to analyze</p>
                <p className="max-w-sm text-xs text-[#A1A1AA]">
                  Paste a message on the left or pick one of the 10 curated sample messages below
                  to inspect its ML risk score, probability, and feature evidence.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-12">
                  <div className="sm:col-span-5">
                    <RiskGauge
                      score={result.risk_score}
                      verdict={result.verdict}
                      label={result.verdict_label}
                    />
                  </div>
                  <div className="flex flex-col justify-between gap-3 sm:col-span-7">
                    <div className="space-y-2.5 rounded-xl border border-[#27272A] bg-[#111114] p-4">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge>{result.channel}</Badge>
                        <Badge>{result.category}</Badge>
                        {result.classification && (
                          <Badge className="capitalize border-[#27272A] text-[#FAFAFA]">
                            Verdict: {result.classification}
                          </Badge>
                        )}
                        {!result.is_demo && (
                          <Badge className="border-[#10B981]/30 text-[#34D399]">
                            {result.model_info?.version ?? "Trained ML"}
                          </Badge>
                        )}
                      </div>

                      {probPercent && (
                        <div className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#18181B] px-3 py-2 text-xs">
                          <span className="text-[#A1A1AA]">Model Fraud Probability</span>
                          <span className="font-mono font-semibold text-[#FAFAFA]">
                            {probPercent}
                          </span>
                        </div>
                      )}

                      {result.is_uncertain && (
                        <div className="flex items-start gap-2 rounded-lg border border-[#F59E0B]/30 bg-[#F59E0B]/10 p-2.5 text-[11px] text-[#FCD34D]">
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                          <span>
                            Model confidence is uncertain — treat as review needed and verify via
                            official channels.
                          </span>
                        </div>
                      )}

                      <h4 className="pt-0.5 text-[11px] font-semibold uppercase tracking-wider text-[#A1A1AA]">
                        Simple Explanation
                      </h4>
                      <p className="text-xs leading-relaxed text-[#FAFAFA]">
                        {result.explanation}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Highlighted Message */}
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
                      Highlighted Phrases ({result.highlighted_phrases.length})
                    </h4>
                    <span className="text-[10px] text-[#71717A]">
                      Hover a highlight to see Model vs. Rule source
                    </span>
                  </div>
                  <HighlightedMessage
                    message={result.message}
                    highlights={highlightPhrases ? result.highlighted_phrases : []}
                  />
                  {expandPhraseDetails && result.highlighted_phrases.length > 0 && (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {result.highlighted_phrases.map((hp, i) => (
                        <div
                          key={`${hp.start}-${i}`}
                          className="rounded-lg border border-[#27272A] bg-[#111114] p-2.5 text-[11px]"
                        >
                          <div className="flex items-center justify-between gap-1.5">
                            <span
                              className={
                                hp.severity === "danger"
                                  ? "font-semibold text-[#F87171]"
                                  : "font-semibold text-[#FBBF24]"
                              }
                            >
                              &ldquo;{hp.phrase}&rdquo;
                            </span>
                            <span className="rounded bg-[#27272A] px-1.5 py-0.5 text-[10px] text-[#A1A1AA]">
                              {hp.source === "model+rule"
                                ? "Model + Rule"
                                : hp.source === "model"
                                ? "Model"
                                : "Rule"}
                            </span>
                          </div>
                          <p className="mt-1 text-[#A1A1AA]">{hp.reason}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Separated Model Evidence & Rule Indicators */}
                <div className="grid gap-3 md:grid-cols-2">
                  <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
                    <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#10B981]">
                      Model Evidence (TF-IDF × Weight)
                    </h4>
                    {!result.model_evidence?.length ? (
                      <p className="mt-2 text-xs text-[#71717A]">
                        No matching vocabulary terms mapped directly to the input text.
                      </p>
                    ) : (
                      <div className="mt-2 space-y-1.5">
                        {result.model_evidence.slice(0, 6).map((ev, idx) => (
                          <div
                            key={`${ev.term}-${idx}`}
                            className="flex items-center justify-between gap-2 text-[11px]"
                          >
                            <span className="truncate text-[#FAFAFA]">
                              &ldquo;{ev.matched_phrase}&rdquo;
                            </span>
                            <span
                              className={`shrink-0 font-mono ${
                                ev.direction === "fraudulent"
                                  ? "text-[#F87171]"
                                  : "text-[#34D399]"
                              }`}
                            >
                              {ev.contribution >= 0 ? "+" : ""}
                              {ev.contribution.toFixed(3)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
                    <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#F59E0B]">
                      Rule-Based Indicators (Supplementary)
                    </h4>
                    {!result.rule_indicators?.length ? (
                      <p className="mt-2 text-xs text-[#71717A]">
                        No supplementary heuristic patterns matched.
                      </p>
                    ) : (
                      <ul className="mt-2 space-y-1.5">
                        {result.rule_indicators.map((ind, idx) => (
                          <li key={`${ind.category}-${idx}`} className="text-[11px] text-[#A1A1AA]">
                            <span
                              className={
                                ind.severity === "danger"
                                  ? "font-medium text-[#F87171]"
                                  : "font-medium text-[#FBBF24]"
                              }
                            >
                              {ind.category}:
                            </span>{" "}
                            {ind.reason}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {/* Recommendations */}
                <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-[#10B981]">
                    Recommended Safe Actions
                  </h4>
                  <ul className="mt-2.5 space-y-2">
                    {result.recommendations.map((rec) => (
                      <li key={rec} className="flex items-start gap-2 text-xs text-[#FAFAFA]">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#10B981]" />
                        <span className="leading-relaxed">{rec}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <p className="text-[11px] leading-relaxed text-[#71717A]">
                  {result.disclaimer ?? EXPERIMENTAL_DISCLAIMER}
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* 10 Sample Messages */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Sample Test Library (10 Messages)</CardTitle>
              <CardDescription>
                Mandatory hackathon set: exactly 5 genuine and 5 fraudulent messages (held out
                from training). Click any card to load it into the scanner.
              </CardDescription>
            </div>
            <div className="flex items-center gap-1 rounded-lg border border-[#27272A] bg-[#111114] p-1">
              {(["all", "genuine", "fraudulent"] as const).map((filter) => (
                <button
                  key={filter}
                  type="button"
                  onClick={() => setSampleFilter(filter)}
                  className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition-colors ${
                    sampleFilter === filter
                      ? "bg-[#27272A] text-[#FAFAFA]"
                      : "text-[#A1A1AA] hover:text-[#FAFAFA]"
                  }`}
                >
                  {filter}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {loadingSamples ? (
            <p className="py-6 text-center text-xs text-[#A1A1AA]">Loading sample messages...</p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {filteredSamples.map((sample) => (
                <button
                  key={sample.id}
                  type="button"
                  onClick={() => handleUseSample(sample)}
                  className="flex flex-col items-start rounded-xl border border-[#27272A] bg-[#111114] p-4 text-left transition-colors hover:border-[#10B981]/50 hover:bg-[#18181B]"
                >
                  <div className="flex w-full items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#FAFAFA]">{sample.title}</span>
                    <div className="flex items-center gap-1.5">
                      <Badge>{sample.channel}</Badge>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                          sample.expected_label === "genuine"
                            ? "border-[#10B981]/30 bg-[#10B981]/10 text-[#34D399]"
                            : "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#F87171]"
                        }`}
                      >
                        {sample.expected_label === "genuine" ? "Genuine" : "Fraudulent"}
                      </span>
                    </div>
                  </div>
                  <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-[#A1A1AA]">
                    {sample.content}
                  </p>
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
