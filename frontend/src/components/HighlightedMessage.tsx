import type { ReactNode } from "react";
import type { HighlightedPhrase } from "@/types/api";

interface HighlightedMessageProps {
  message: string;
  highlights: HighlightedPhrase[];
}

export function HighlightedMessage({ message, highlights }: HighlightedMessageProps) {
  if (!highlights.length) {
    return (
      <div className="rounded-lg border border-[#27272A] bg-[#111114] p-4 text-sm leading-relaxed text-[#FAFAFA]">
        {message}
      </div>
    );
  }

  const sorted = [...highlights].sort((a, b) => a.start - b.start);
  const parts: ReactNode[] = [];
  let cursor = 0;

  sorted.forEach((item, index) => {
    const safeStart = Math.max(cursor, Math.min(item.start, message.length));
    const safeEnd = Math.max(safeStart, Math.min(item.end, message.length));
    if (safeStart > cursor) {
      parts.push(<span key={`text-${index}`}>{message.slice(cursor, safeStart)}</span>);
    }
    const isDanger = item.severity === "danger";
    const sourceTag =
      item.source === "model+rule"
        ? "Model + Rule"
        : item.source === "model"
        ? "Model"
        : "Rule";
    parts.push(
      <mark
        key={`mark-${index}`}
        title={`[${sourceTag}] ${item.category}: ${item.reason}`}
        className={
          isDanger
            ? "rounded bg-[#EF4444]/20 px-1 py-0.5 text-[#FCA5A5] ring-1 ring-[#EF4444]/40"
            : "rounded bg-[#F59E0B]/20 px-1 py-0.5 text-[#FCD34D] ring-1 ring-[#F59E0B]/40"
        }
      >
        {message.slice(safeStart, safeEnd)}
      </mark>
    );
    cursor = safeEnd;
  });

  if (cursor < message.length) {
    parts.push(<span key="text-end">{message.slice(cursor)}</span>);
  }

  return (
    <div className="rounded-lg border border-[#27272A] bg-[#111114] p-4 text-sm leading-7 text-[#FAFAFA] whitespace-pre-wrap break-words">
      {parts}
    </div>
  );
}
