import { Link } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  FileSearch,
  Link2,
  Lock,
  MessageSquareWarning,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { Button, Card } from "@/components/ui/Primitives";

const FEATURES = [
  {
    icon: MessageSquareWarning,
    title: "Risk Score (0–100)",
    description:
      "Instantly rate pasted SMS, WhatsApp messages, or emails on a clear 0–100 scale with Genuine, Suspicious, or High-Risk verdicts.",
  },
  {
    icon: FileSearch,
    title: "Suspicious Phrase Highlighting",
    description:
      "Spot urgency traps, fake prize claims, fee demands, and OTP requests highlighted directly inside the original message.",
  },
  {
    icon: Sparkles,
    title: "Plain-Language Explanations",
    description:
      "No jargon. Every warning explains in simple everyday words why a message looks dangerous and what scammers are trying to do.",
  },
  {
    icon: Link2,
    title: "URL Structure Inspection",
    description:
      "Inspect suspicious links offline for unencrypted HTTP, shortened domains, raw IP addresses, and high-abuse extensions.",
  },
];

const STEPS = [
  {
    step: "01",
    title: "Paste a message or link",
    description: "Drop in a suspicious SMS, WhatsApp forward, email, or web address.",
  },
  {
    step: "02",
    title: "Analyze risk signals",
    description:
      "Sprint 1 runs deterministic demo checks; Sprint 2 integrates trained TF-IDF, DistilBERT, spaCy, and SHAP.",
  },
  {
    step: "03",
    title: "Act safely with clarity",
    description:
      "Review highlighted red flags, read the simple explanation, and follow recommended next steps.",
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#09090B] text-[#FAFAFA]">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-[#27272A] bg-[#09090B]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 md:px-6">
          <BrandLogo />
          <nav className="hidden items-center gap-6 text-sm text-[#A1A1AA] md:flex">
            <a href="#features" className="transition-colors hover:text-[#FAFAFA]">
              Features
            </a>
            <a href="#how-it-works" className="transition-colors hover:text-[#FAFAFA]">
              How it works
            </a>
            <a href="#privacy" className="transition-colors hover:text-[#FAFAFA]">
              Privacy
            </a>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link to="/login">
              <Button variant="ghost" size="sm">
                Sign in
              </Button>
            </Link>
            <Link to="/app/scanner">
              <Button size="sm">
                Start Scanning
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="mx-auto max-w-6xl px-4 pb-16 pt-16 md:px-6 md:pt-24">
        <div className="mx-auto max-w-3xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#10B981]/30 bg-[#10B981]/10 px-3 py-1 text-xs font-medium text-[#34D399]">
            <ShieldCheck className="h-3.5 w-3.5" />
            Sprintathon C-I · &ldquo;The Prize Message&rdquo;
          </div>
          <h1 className="mt-6 text-4xl font-bold tracking-tight text-[#FAFAFA] sm:text-5xl md:text-6xl">
            Think Smart.{" "}
            <span className="text-[#10B981]">Stay Secure.</span>
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-[#A1A1AA] sm:text-lg">
            CYVORA helps everyday people detect fraudulent SMS messages, WhatsApp scams,
            phishing emails, and risky links before they lose money or personal data.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link to="/app/scanner">
              <Button size="lg">
                Start Scanning
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/app">
              <Button variant="secondary" size="lg">
                Open Dashboard
              </Button>
            </Link>
          </div>
          <p className="mt-4 text-xs text-[#A1A1AA]">
            Sprint 1 foundation includes 10 sample messages (5 genuine, 5 fraudulent) and clearly
            labelled deterministic demo results.
          </p>
        </div>

        {/* Product Preview Card */}
        <div className="mx-auto mt-14 max-w-4xl rounded-2xl border border-[#27272A] bg-[#111114] p-4 shadow-2xl md:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#27272A] pb-3">
            <span className="text-xs font-medium text-[#A1A1AA]">
              Sample Detection Preview (Demo Data)
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#EF4444]/30 bg-[#EF4444]/10 px-2.5 py-0.5 text-xs font-medium text-[#F87171]">
              Risk Score: 96 / 100 · High Risk
            </span>
          </div>
          <p className="mt-4 rounded-lg border border-[#27272A] bg-[#18181B] p-4 text-sm leading-7 text-[#FAFAFA]">
            <mark className="rounded bg-[#EF4444]/20 px-1 py-0.5 text-[#FCA5A5] ring-1 ring-[#EF4444]/40">
              CONGRATULATIONS!
            </mark>{" "}
            You have won Rs. 5,00,000 in the Grand Lucky Draw!{" "}
            <mark className="rounded bg-[#F59E0B]/20 px-1 py-0.5 text-[#FCD34D] ring-1 ring-[#F59E0B]/40">
              Act NOW within 15 minutes
            </mark>{" "}
            and pay a{" "}
            <mark className="rounded bg-[#EF4444]/20 px-1 py-0.5 text-[#FCA5A5] ring-1 ring-[#EF4444]/40">
              processing fee
            </mark>{" "}
            of Rs. 1,999. Click{" "}
            <mark className="rounded bg-[#EF4444]/20 px-1 py-0.5 text-[#FCA5A5] ring-1 ring-[#EF4444]/40">
              http://claim-prize-reward.xyz/win
            </mark>{" "}
            and send your{" "}
            <mark className="rounded bg-[#EF4444]/20 px-1 py-0.5 text-[#FCA5A5] ring-1 ring-[#EF4444]/40">
              OTP
            </mark>
            .
          </p>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-[#27272A] bg-[#111114]/60 py-16 md:py-20">
        <div className="mx-auto max-w-6xl px-4 md:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#10B981]">
              Detection Capabilities
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">
              Clear answers when a message feels off
            </h2>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <Card key={title} className="p-5 transition-colors hover:border-[#3F3F46]">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#10B981]/25 bg-[#10B981]/10 text-[#10B981]">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="mt-4 text-sm font-semibold text-[#FAFAFA]">{title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-[#A1A1AA]">{description}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="py-16 md:py-20">
        <div className="mx-auto max-w-6xl px-4 md:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#10B981]">
              How It Works
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">
              From pasted text to safe decision in seconds
            </h2>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {STEPS.map((item) => (
              <Card key={item.step} className="p-5">
                <span className="font-mono text-xs font-semibold text-[#10B981]">
                  STEP {item.step}
                </span>
                <h3 className="mt-3 text-base font-semibold text-[#FAFAFA]">{item.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-[#A1A1AA]">{item.description}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Security & Privacy */}
      <section id="privacy" className="border-t border-[#27272A] bg-[#111114]/60 py-16 md:py-20">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 md:grid-cols-2 md:items-center md:px-6">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-[#10B981]">
              Security &amp; Privacy
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">
              Transparent by design. No hidden claims.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#A1A1AA]">
              CYVORA never auto-visits suspicious links you paste during Sprint 1, and clearly
              distinguishes deterministic demo results from future trained AI models.
            </p>
          </div>
          <div className="grid gap-3">
            {[
              { icon: Lock, text: "No hardcoded secrets or silent background tracking." },
              { icon: Eye, text: "Explicit demo badges on every Sprint 1 response and chart." },
              {
                icon: CheckCircle2,
                text: "Offline URL checks prevent accidental requests to phishing hosts.",
              },
            ].map(({ icon: Icon, text }) => (
              <div
                key={text}
                className="flex items-start gap-3 rounded-xl border border-[#27272A] bg-[#18181B] p-4 text-xs text-[#FAFAFA]"
              >
                <Icon className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" />
                <span className="leading-relaxed">{text}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#27272A] py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-xs text-[#A1A1AA] sm:flex-row md:px-6">
          <BrandLogo />
          <p>
            CYVORA · Sprint 1 Foundation for Sprintathon C-I (&ldquo;The Prize Message&rdquo;).
          </p>
          <div className="flex items-center gap-4">
            <Link to="/app" className="hover:text-[#FAFAFA]">
              Dashboard
            </Link>
            <Link to="/app/scanner" className="hover:text-[#FAFAFA]">
              Scanner
            </Link>
            <Link to="/login" className="hover:text-[#FAFAFA]">
              Sign in
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
