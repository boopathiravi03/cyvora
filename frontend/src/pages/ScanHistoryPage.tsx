import { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Eye, Search, X } from "lucide-react";
import { HighlightedMessage } from "@/components/HighlightedMessage";
import { VerdictBadge } from "@/components/VerdictBadge";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  DemoNoticeBanner,
  ErrorState,
  LoadingState,
} from "@/components/ui/Primitives";
import { formatRelativeDate } from "@/lib/utils";
import { api } from "@/services/api";
import type { Channel, ScanDetailResponse, ScanHistoryItem, Verdict } from "@/types/api";

export function ScanHistoryPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [search, setSearch] = useState(searchParams.get("search") ?? "");
  const [verdict, setVerdict] = useState<Verdict | "">("");
  const [channel, setChannel] = useState<Channel | "">("");
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [items, setItems] = useState<ScanHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedDetail, setSelectedDetail] = useState<ScanDetailResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    const querySearch = searchParams.get("search") ?? "";
    setSearch(querySearch);
    setPage(1);
  }, [searchParams]);

  useEffect(() => {
    if (!selectedDetail) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedDetail(null);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [selectedDetail]);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getHistory({
        search,
        verdict,
        channel,
        page,
        page_size: pageSize,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
      setNotice(res.demo_notice);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load scan history.");
    } finally {
      setLoading(false);
    }
  }, [search, verdict, channel, page]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadHistory();
    }, 150);
    return () => clearTimeout(timer);
  }, [loadHistory]);

  const openDetails = async (item: ScanHistoryItem) => {
    setDetailLoading(true);
    try {
      const detail = await api.getScanDetail(item.id);
      setSelectedDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch scan details.");
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {notice && <DemoNoticeBanner message={notice} />}

      <Card>
        <CardHeader>
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <CardTitle>Message Scan History</CardTitle>
              <CardDescription>
                Your private persisted PostgreSQL scan records ({total} total).
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#A1A1AA]" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Search messages or category..."
                  className="h-9 w-52 rounded-lg border border-[#27272A] bg-[#111114] pl-8 pr-3 text-xs text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
                />
              </div>
              <select
                value={verdict}
                onChange={(e) => {
                  setVerdict(e.target.value as Verdict | "");
                  setPage(1);
                }}
                aria-label="Filter by verdict"
                className="h-9 rounded-lg border border-[#27272A] bg-[#111114] px-3 text-xs text-[#FAFAFA] focus:border-[#10B981]/60 focus:outline-none"
              >
                <option value="">All verdicts</option>
                <option value="genuine">Genuine</option>
                <option value="suspicious">Suspicious</option>
                <option value="high_risk">High Risk</option>
              </select>
              <select
                value={channel}
                onChange={(e) => {
                  setChannel(e.target.value as Channel | "");
                  setPage(1);
                }}
                aria-label="Filter by channel"
                className="h-9 rounded-lg border border-[#27272A] bg-[#111114] px-3 text-xs text-[#FAFAFA] focus:border-[#10B981]/60 focus:outline-none"
              >
                <option value="">All channels</option>
                <option value="SMS">SMS</option>
                <option value="WhatsApp">WhatsApp</option>
                <option value="Email">Email</option>
                <option value="Other">Other</option>
              </select>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {loading ? (
            <LoadingState label="Loading scan history..." />
          ) : error ? (
            <ErrorState message={error} onRetry={loadHistory} />
          ) : items.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#27272A] bg-[#111114]/60 px-6 py-12 text-center text-xs text-[#A1A1AA]">
              No scans found for your account matching this filter.
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-xs">
                  <thead className="border-b border-[#27272A] text-[#A1A1AA]">
                    <tr>
                      <th className="py-2.5 pr-4 font-medium">Date &amp; Time</th>
                      <th className="py-2.5 pr-4 font-medium">Channel</th>
                      <th className="py-2.5 pr-4 font-medium">Category</th>
                      <th className="py-2.5 pr-4 font-medium">Message Preview</th>
                      <th className="py-2.5 pr-4 font-medium">Risk Score</th>
                      <th className="py-2.5 pr-4 font-medium">Verdict</th>
                      <th className="py-2.5 text-right font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#27272A]">
                    {items.map((item) => (
                      <tr key={item.id} className="hover:bg-[#111114]/70">
                        <td className="py-3 pr-4 whitespace-nowrap text-[#71717A]">
                          {formatRelativeDate(item.timestamp)}
                        </td>
                        <td className="py-3 pr-4">
                          <Badge>{item.channel}</Badge>
                        </td>
                        <td className="py-3 pr-4 text-[#A1A1AA]">{item.category}</td>
                        <td className="max-w-xs truncate py-3 pr-4 text-[#FAFAFA]">{item.snippet}</td>
                        <td className="py-3 pr-4 font-mono text-[#FAFAFA]">{item.risk_score}/100</td>
                        <td className="py-3 pr-4">
                          <VerdictBadge verdict={item.verdict} />
                        </td>
                        <td className="py-3 text-right">
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={detailLoading}
                            onClick={() => void openDetails(item)}
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Details
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex items-center justify-between border-t border-[#27272A] pt-3 text-xs text-[#A1A1AA]">
                <span>
                  Page <span className="font-mono text-[#FAFAFA]">{page}</span> of{" "}
                  <span className="font-mono text-[#FAFAFA]">{totalPages}</span> ({total} records)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Prev
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Details Modal */}
      {selectedDetail && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedDetail(null);
          }}
        >
          <Card className="max-h-[88vh] w-full max-w-2xl overflow-y-auto p-5 shadow-2xl">
            <div className="flex items-start justify-between gap-3 border-b border-[#27272A] pb-3">
              <div>
                <h3 className="text-sm font-semibold text-[#FAFAFA]">Persisted Scan Record</h3>
                <p className="mt-0.5 text-[11px] text-[#A1A1AA]">
                  {selectedDetail.id} · {formatRelativeDate(selectedDetail.timestamp)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedDetail(null)}
                className="rounded-md p-1 text-[#A1A1AA] hover:bg-[#27272A] hover:text-[#FAFAFA]"
                aria-label="Close details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-3 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <VerdictBadge verdict={selectedDetail.verdict} />
                <Badge>Score: {selectedDetail.risk_score}/100</Badge>
                {selectedDetail.fraud_probability !== null && (
                  <Badge>
                    p(fraud): {(selectedDetail.fraud_probability * 100).toFixed(1)}%
                  </Badge>
                )}
                <Badge>{selectedDetail.channel}</Badge>
                <Badge>{selectedDetail.category}</Badge>
                <Badge className="border-[#10B981]/30 text-[#34D399]">
                  {selectedDetail.model_version}
                </Badge>
              </div>

              <HighlightedMessage
                message={selectedDetail.message}
                highlights={selectedDetail.highlights}
              />

              <div className="rounded-lg border border-[#27272A] bg-[#111114] p-3.5 leading-relaxed text-[#FAFAFA]">
                {selectedDetail.explanation}
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="secondary" size="sm" onClick={() => setSelectedDetail(null)}>
                  Close
                </Button>
                <Button
                  size="sm"
                  onClick={() => {
                    const msg = selectedDetail.message;
                    setSelectedDetail(null);
                    navigate("/app/scanner", { state: { prefill: msg } });
                  }}
                >
                  Re-scan in Scanner
                </Button>
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
