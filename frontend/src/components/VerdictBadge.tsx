import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import type { Verdict } from "@/types/api";
import { cn } from "@/lib/utils";

const verdictConfig: Record<
  Verdict,
  { label: string; classes: string; icon: typeof CheckCircle2 }
> = {
  genuine: {
    label: "Genuine",
    classes: "border-[#10B981]/30 bg-[#10B981]/10 text-[#34D399]",
    icon: CheckCircle2,
  },
  suspicious: {
    label: "Suspicious",
    classes: "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#FBBF24]",
    icon: AlertTriangle,
  },
  high_risk: {
    label: "High Risk",
    classes: "border-[#EF4444]/30 bg-[#EF4444]/10 text-[#F87171]",
    icon: ShieldAlert,
  },
};

export function VerdictBadge({
  verdict,
  labelOverride,
  className,
}: {
  verdict: Verdict;
  labelOverride?: string;
  className?: string;
}) {
  const cfg = verdictConfig[verdict];
  const Icon = cfg.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        cfg.classes,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5" />
      {labelOverride ?? cfg.label}
    </span>
  );
}
