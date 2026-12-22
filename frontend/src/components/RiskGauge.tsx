import type { Verdict } from "@/types/api";

interface RiskGaugeProps {
  score: number;
  verdict: Verdict;
  label: string;
}

export function RiskGauge({ score, verdict, label }: RiskGaugeProps) {
  const clamped = Math.max(0, Math.min(100, score));
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  const strokeColor =
    verdict === "high_risk" ? "#EF4444" : verdict === "suspicious" ? "#F59E0B" : "#10B981";

  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-[#27272A] bg-[#111114] p-5">
      <div className="relative h-36 w-36">
        <svg className="h-full w-full -rotate-90" viewBox="0 0 128 128">
          <circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke="#27272A"
            strokeWidth="10"
          />
          <circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke={strokeColor}
            strokeWidth="10"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            className="transition-all duration-700 ease-out"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-mono text-3xl font-bold tracking-tight text-[#FAFAFA]">
            {clamped}
          </span>
          <span className="text-[11px] font-medium text-[#A1A1AA]">/ 100 risk</span>
        </div>
      </div>
      <p className="mt-2 text-sm font-semibold" style={{ color: strokeColor }}>
        {label}
      </p>
      <p className="mt-0.5 text-[11px] text-[#A1A1AA]">0 = Safe · 100 = Severe Risk</p>
    </div>
  );
}
