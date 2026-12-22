import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ShieldAlert,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { VerdictBadge } from "@/components/VerdictBadge";
import {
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
import type { DashboardResponse } from "@/types/api";

export function DashboardOverviewPage() {
  const navigate = useNavigate();
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [quickMessage, setQuickMessage] = useState("");

  const fetchDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDashboard();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchDashboard();
  }, [fetchDashboard]);

  const handleQuickScan = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickMessage.trim()) return;
    navigate("/app/scanner", { state: { prefill: quickMessage.trim() } });
  };

  if (loading) return <LoadingState label="Loading dashboard overview..." />;
  if (error || !data) {
    return <ErrorState message={error ?? "No data available."} onRetry={fetchDashboard} />;
  }

  const statCards = [
    {
      label: "Total Messages Scanned",
      value: data.summary.total_scanned,
      icon: Activity,
      accent: "text-[#FAFAFA]",
      iconBg: "bg-[#27272A] text-[#FAFAFA]",
    },
    {
      label: "Genuine Messages",
      value: data.summary.genuine_count,
      icon: CheckCircle2,
      accent: "text-[#10B981]",
      iconBg: "bg-[#10B981]/10 text-[#10B981]",
    },
    {
      label: "Suspicious Messages",
      value: data.summary.suspicious_count,
      icon: AlertTriangle,
      accent: "text-[#F59E0B]",
      iconBg: "bg-[#F59E0B]/10 text-[#F59E0B]",
    },
    {
      label: "High-Risk Messages",
      value: data.summary.high_risk_count,
      icon: ShieldAlert,
      accent: "text-[#EF4444]",
      iconBg: "bg-[#EF4444]/10 text-[#EF4444]",
    },
  ];

  return (
    <div className="space-y-5">
      <DemoNoticeBanner message={data.demo_notice} />

      {/* Stat Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {statCards.map(({ label, value, icon: Icon, accent, iconBg }) => (
          <Card key={label} className="p-5">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-[#A1A1AA]">{label}</p>
                <p className={`mt-2 font-mono text-3xl font-bold tracking-tight ${accent}`}>
                  {value}
                </p>
              </div>
              <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${iconBg}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>
            <p className="mt-2 text-[11px] text-[#71717A]">From PostgreSQL scans</p>
          </Card>
        ))}
      </div>

      {/* Quick Scan Bar */}
      <Card className="p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[#FAFAFA]">Quick Message Scan</h2>
            <p className="text-xs text-[#A1A1AA]">
              Paste a suspicious SMS, WhatsApp text, or prize message to inspect it immediately.
            </p>
          </div>
          <form onSubmit={handleQuickScan} className="flex w-full gap-2 md:max-w-xl">
            <input
              type="text"
              value={quickMessage}
              onChange={(e) => setQuickMessage(e.target.value)}
              placeholder="e.g. Congratulations! You won a cash prize..."
              className="h-9 flex-1 rounded-lg border border-[#27272A] bg-[#111114] px-3 text-xs text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
            />
            <Button type="submit" size="md">
              Scan
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </form>
        </div>
      </Card>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Risk Distribution</CardTitle>
            <CardDescription>Breakdown of your persisted scans by verdict</CardDescription>
          </CardHeader>
          <CardContent>
            {data.summary.total_scanned === 0 ? (
              <div className="flex h-52 flex-col items-center justify-center rounded-lg border border-dashed border-[#27272A] bg-[#111114]/60 px-4 text-center text-xs text-[#A1A1AA]">
                No scans yet. Run your first scan in AI Message Scanner to populate charts.
              </div>
            ) : (
              <>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.risk_distribution}
                        dataKey="count"
                        nameKey="label"
                        cx="50%"
                        cy="50%"
                        innerRadius={52}
                        outerRadius={80}
                        paddingAngle={3}
                        stroke="#09090B"
                        strokeWidth={2}
                      >
                        {data.risk_distribution.map((entry) => (
                          <Cell key={entry.label} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#111114",
                          border: "1px solid #27272A",
                          borderRadius: "8px",
                          fontSize: "12px",
                          color: "#FAFAFA",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-center gap-4 text-xs">
                  {data.risk_distribution.map((item) => (
                    <div key={item.label} className="flex items-center gap-1.5 text-[#A1A1AA]">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: item.color }}
                      />
                      <span>{item.label}</span>
                      <span className="font-mono text-[#FAFAFA]">{item.count}</span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Scam Categories</CardTitle>
            <CardDescription>Top categories from your saved scans</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            {data.scam_categories.length === 0 ? (
              <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-[#27272A] bg-[#111114]/60 px-4 text-center text-xs text-[#A1A1AA]">
                Category stats will appear after your first message scan.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={data.scam_categories}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 10, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#27272A" horizontal={false} />
                  <XAxis type="number" stroke="#71717A" fontSize={11} allowDecimals={false} />
                  <YAxis
                    type="category"
                    dataKey="category"
                    stroke="#A1A1AA"
                    fontSize={11}
                    width={126}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#111114",
                      border: "1px solid #27272A",
                      borderRadius: "8px",
                      fontSize: "12px",
                      color: "#FAFAFA",
                    }}
                  />
                  <Bar dataKey="count" fill="#10B981" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>Recent Scanning Activity</CardTitle>
            <CardDescription>Your latest persisted message scans from PostgreSQL</CardDescription>
          </div>
          <Button variant="secondary" size="sm" onClick={() => navigate("/app/history")}>
            View all
          </Button>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {data.recent_activity.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#27272A] bg-[#111114]/60 px-6 py-10 text-center text-xs text-[#A1A1AA]">
              No scan history recorded yet.{" "}
              <button
                type="button"
                onClick={() => navigate("/app/scanner")}
                className="font-medium text-[#10B981] hover:underline"
              >
                Scan a message
              </button>{" "}
              to get started.
            </div>
          ) : (
            <table className="w-full min-w-[640px] text-left text-xs">
              <thead className="border-b border-[#27272A] text-[#A1A1AA]">
                <tr>
                  <th className="py-2.5 pr-4 font-medium">Channel</th>
                  <th className="py-2.5 pr-4 font-medium">Message Preview</th>
                  <th className="py-2.5 pr-4 font-medium">Score</th>
                  <th className="py-2.5 pr-4 font-medium">Verdict</th>
                  <th className="py-2.5 font-medium">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#27272A]">
                {data.recent_activity.map((item) => (
                  <tr key={item.id} className="hover:bg-[#111114]/70">
                    <td className="py-3 pr-4 font-medium text-[#FAFAFA]">{item.channel}</td>
                    <td className="max-w-sm truncate py-3 pr-4 text-[#A1A1AA]">{item.snippet}</td>
                    <td className="py-3 pr-4 font-mono text-[#FAFAFA]">{item.risk_score}/100</td>
                    <td className="py-3 pr-4">
                      <VerdictBadge verdict={item.verdict} />
                    </td>
                    <td className="py-3 text-[#71717A]">{formatRelativeDate(item.timestamp)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
