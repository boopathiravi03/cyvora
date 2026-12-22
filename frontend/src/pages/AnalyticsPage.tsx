import { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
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
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  DemoNoticeBanner,
  ErrorState,
  LoadingState,
} from "@/components/ui/Primitives";
import { api } from "@/services/api";
import type { AnalyticsResponse } from "@/types/api";

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAnalytics();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  if (loading) return <LoadingState label="Loading analytics..." />;
  if (error || !data) {
    return <ErrorState message={error ?? "No analytics data."} onRetry={loadAnalytics} />;
  }

  return (
    <div className="space-y-5">
      <DemoNoticeBanner message={data.demo_notice} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-5">
          <p className="text-xs text-[#A1A1AA]">Total Stored Scans</p>
          <p className="mt-2 font-mono text-2xl font-bold text-[#FAFAFA]">
            {data.overview.total_scanned}
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-[#A1A1AA]">Flagged (Suspicious + High)</p>
          <p className="mt-2 font-mono text-2xl font-bold text-[#F59E0B]">
            {data.overview.suspicious_count + data.overview.high_risk_count}
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-[#A1A1AA]">High-Risk Share</p>
          <p className="mt-2 font-mono text-2xl font-bold text-[#EF4444]">
            {data.overview.total_scanned > 0
              ? Math.round((data.overview.high_risk_count / data.overview.total_scanned) * 100)
              : 0}
            %
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-[#A1A1AA]">Flagged Rate</p>
          <p className="mt-2 font-mono text-2xl font-bold text-[#10B981]">
            {data.overview.detection_rate_percent}%
          </p>
        </Card>
      </div>

      {/* Trends */}
      <Card>
        <CardHeader>
          <CardTitle>7-Day Scanning Trends</CardTitle>
          <CardDescription>Persisted genuine, suspicious, and high-risk scan volume</CardDescription>
        </CardHeader>
        <CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.scanning_trends} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#27272A" vertical={false} />
              <XAxis dataKey="period" stroke="#A1A1AA" fontSize={11} />
              <YAxis stroke="#71717A" fontSize={11} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#111114",
                  border: "1px solid #27272A",
                  borderRadius: "8px",
                  fontSize: "12px",
                  color: "#FAFAFA",
                }}
              />
              <Area
                type="monotone"
                dataKey="genuine"
                stackId="1"
                stroke="#10B981"
                fill="#10B981"
                fillOpacity={0.2}
                name="Genuine"
              />
              <Area
                type="monotone"
                dataKey="suspicious"
                stackId="1"
                stroke="#F59E0B"
                fill="#F59E0B"
                fillOpacity={0.2}
                name="Suspicious"
              />
              <Area
                type="monotone"
                dataKey="high_risk"
                stackId="1"
                stroke="#EF4444"
                fill="#EF4444"
                fillOpacity={0.2}
                name="High Risk"
              />
            </AreaChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Risk Distribution</CardTitle>
            <CardDescription>Your stored verdict ratios</CardDescription>
          </CardHeader>
          <CardContent>
            {data.overview.total_scanned === 0 ? (
              <div className="flex h-48 items-center justify-center rounded-lg border border-dashed border-[#27272A] bg-[#111114]/60 text-xs text-[#A1A1AA]">
                No scans yet.
              </div>
            ) : (
              <>
                <div className="h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.risk_distribution}
                        dataKey="count"
                        nameKey="label"
                        cx="50%"
                        cy="50%"
                        innerRadius={44}
                        outerRadius={72}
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
                <div className="mt-2 flex flex-wrap items-center justify-center gap-3 text-[11px]">
                  {data.risk_distribution.map((item) => (
                    <div key={item.label} className="flex items-center gap-1.5 text-[#A1A1AA]">
                      <span
                        className="h-2 w-2 rounded-full"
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
            <CardDescription>Top detected categories</CardDescription>
          </CardHeader>
          <CardContent className="h-60">
            {data.scam_categories.length === 0 ? (
              <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-[#27272A] bg-[#111114]/60 text-xs text-[#A1A1AA]">
                No scans yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.scam_categories} layout="vertical" margin={{ left: 8, right: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#27272A" horizontal={false} />
                  <XAxis type="number" stroke="#71717A" fontSize={11} allowDecimals={false} />
                  <YAxis type="category" dataKey="category" stroke="#A1A1AA" fontSize={10} width={112} />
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

        <Card>
          <CardHeader>
            <CardTitle>Channel Breakdown</CardTitle>
            <CardDescription>Messages by source platform</CardDescription>
          </CardHeader>
          <CardContent className="h-60">
            {data.channel_breakdown.length === 0 ? (
              <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-[#27272A] bg-[#111114]/60 text-xs text-[#A1A1AA]">
                No scans yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.channel_breakdown} margin={{ left: -12, right: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#27272A" vertical={false} />
                  <XAxis dataKey="channel" stroke="#A1A1AA" fontSize={11} />
                  <YAxis stroke="#71717A" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#111114",
                      border: "1px solid #27272A",
                      borderRadius: "8px",
                      fontSize: "12px",
                      color: "#FAFAFA",
                    }}
                  />
                  <Bar dataKey="count" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
