import { ShieldCheck } from "lucide-react";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  compact?: boolean;
  className?: string;
}

export function BrandLogo({ compact = false, className }: BrandLogoProps) {
  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#10B981]/30 bg-[#10B981]/10 text-[#10B981]">
        <ShieldCheck className="h-4 w-4" strokeWidth={2.2} />
      </div>
      {!compact && (
        <div className="flex flex-col leading-none">
          <span className="text-[15px] font-semibold tracking-tight text-[#FAFAFA]">
            CYVORA
          </span>
          <span className="mt-0.5 text-[10px] font-medium tracking-wide text-[#A1A1AA]">
            Think Smart. Stay Secure.
          </span>
        </div>
      )}
    </div>
  );
}
