"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { DollarSign, Target, Users, TrendingUp, Activity as ActivityIcon, Percent } from "lucide-react";
import { api } from "@/lib/api";
import { formatCompactCurrency, formatCurrency } from "@/lib/utils";
import { PageContainer, PageHeader } from "@/components/shell/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { DashboardKpis } from "@/lib/types";

const PIE_COLORS = ["#6366f1", "#8b5cf6", "#ec4899", "#f59e0b", "#10b981", "#0ea5e9", "#14b8a6"];

// Shared tooltip styling — themed via CSS vars so text stays legible in dark mode.
const TOOLTIP = {
  contentStyle: {
    borderRadius: 12,
    border: "1px solid hsl(var(--border))",
    background: "hsl(var(--popover))",
    color: "hsl(var(--popover-foreground))",
  },
  labelStyle: { color: "hsl(var(--popover-foreground))" },
  itemStyle: { color: "hsl(var(--popover-foreground))" },
} as const;

interface FunnelStage { name: string; count: number; total_amount: number; color?: string }
interface RevenuePoint { month: string; value: number }
interface SourceCount { label: string; count: number }
interface Salesperson { name: string; won_value: number; deal_count: number }

export default function DashboardPage() {
  const kpis = useQuery({ queryKey: ["kpis"], queryFn: () => api.get<DashboardKpis>("/dashboard/kpis") });
  const funnel = useQuery({ queryKey: ["funnel"], queryFn: () => api.get<FunnelStage[]>("/dashboard/funnel") });
  const revenue = useQuery({ queryKey: ["revenue"], queryFn: () => api.get<RevenuePoint[]>("/dashboard/revenue-trend") });
  const sources = useQuery({ queryKey: ["sources"], queryFn: () => api.get<SourceCount[]>("/dashboard/leads-by-source") });
  const reps = useQuery({ queryKey: ["reps"], queryFn: () => api.get<Salesperson[]>("/dashboard/top-salespersons") });

  const k = kpis.data;

  return (
    <PageContainer>
      <PageHeader title="Dashboard" description="Your revenue command center." />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {kpis.isLoading || !k ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)
        ) : (
          <>
            <StatCard label="Open pipeline" value={formatCompactCurrency(k.total_open_pipeline)} icon={DollarSign} hint="across open deals" />
            <StatCard label="Weighted forecast" value={formatCompactCurrency(k.weighted_pipeline)} icon={TrendingUp} hint="probability-adjusted" />
            <StatCard label="Won this month" value={formatCompactCurrency(k.won_value_this_month)} icon={Target} hint="closed revenue" />
            <StatCard label="Win rate" value={`${k.win_rate}%`} icon={Percent} hint="closed deals won" />
          </>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {k && (
          <>
            <StatCard label="New leads" value={String(k.new_leads_this_month)} icon={Users} hint="this month" />
            <StatCard label="Open opportunities" value={String(k.open_opportunities)} icon={Target} />
            <StatCard label="Activities due today" value={String(k.activities_due_today)} icon={ActivityIcon} />
            <StatCard label="Avg deal size" value={formatCompactCurrency(k.avg_deal_size)} icon={DollarSign} />
          </>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Revenue trend</CardTitle></CardHeader>
          <CardContent className="h-72">
            {revenue.data && revenue.data.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={revenue.data} margin={{ left: -10, right: 8, top: 8 }}>
                  <defs>
                    <linearGradient id="rev" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#6366f1" stopOpacity={0.35} />
                      <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                  <XAxis dataKey="month" tick={{ fontSize: 12 }} className="fill-muted-foreground" axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 12 }} className="fill-muted-foreground" axisLine={false} tickLine={false} tickFormatter={(v) => formatCompactCurrency(v)} />
                  <Tooltip formatter={(v: number) => formatCurrency(v)} {...TOOLTIP} />
                  <Area type="monotone" dataKey="value" stroke="#6366f1" strokeWidth={2} fill="url(#rev)" />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">No revenue data yet.</div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Leads by source</CardTitle></CardHeader>
          <CardContent className="h-72">
            {sources.data && sources.data.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={sources.data} dataKey="count" nameKey="label" cx="50%" cy="50%" innerRadius={50} outerRadius={80} paddingAngle={3}>
                    {sources.data.map((_, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                  </Pie>
                  <Tooltip {...TOOLTIP} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">No lead data yet.</div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Pipeline funnel</CardTitle></CardHeader>
          <CardContent className="h-72">
            {funnel.data && funnel.data.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={funnel.data} margin={{ left: -10, right: 8, top: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} className="fill-muted-foreground" axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 12 }} className="fill-muted-foreground" axisLine={false} tickLine={false} />
                  <Tooltip {...TOOLTIP} />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                    {funnel.data.map((s, i) => <Cell key={i} fill={s.color || PIE_COLORS[i % PIE_COLORS.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">No pipeline data yet.</div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Top performers</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {reps.data && reps.data.length > 0 ? (
              reps.data.map((r, i) => (
                <div key={i} className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="flex size-6 items-center justify-center rounded-full bg-secondary text-xs font-semibold">{i + 1}</span>
                    <span className="text-sm font-medium">{r.name}</span>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold">{formatCompactCurrency(r.won_value)}</p>
                    <p className="text-xs text-muted-foreground">{r.deal_count} deals</p>
                  </div>
                </div>
              ))
            ) : (
              <p className="py-8 text-center text-sm text-muted-foreground">No closed deals yet.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}
