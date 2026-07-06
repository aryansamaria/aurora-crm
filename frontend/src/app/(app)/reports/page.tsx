"use client";

import { useQuery } from "@tanstack/react-query";
import { TrendingUp, AlertTriangle, Clock, CalendarCheck } from "lucide-react";
import { api } from "@/lib/api";
import { formatCompactCurrency, formatCurrency } from "@/lib/utils";
import { PageContainer, PageHeader } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatCard } from "@/components/ui/stat-card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/empty-state";

interface Forecast {
  open_count: number; open_value: number; weighted_value: number;
  won_count: number; won_value: number; lost_count: number; win_rate: number;
}
interface InsightItem { id: string; name: string; amount: number }
interface Insights {
  stalled: InsightItem[];
  closing_this_month: InsightItem[];
  at_risk: InsightItem[];
}

function InsightList({ title, icon: Icon, items }: { title: string; icon: React.ElementType; items?: InsightItem[] }) {
  return (
    <Card>
      <CardHeader className="flex-row items-center gap-2 space-y-0">
        <Icon className="size-4 text-muted-foreground" />
        <CardTitle className="text-sm">{title}</CardTitle>
        <span className="ml-auto text-sm text-muted-foreground">{items?.length ?? 0}</span>
      </CardHeader>
      <CardContent className="space-y-2">
        {items && items.length ? (
          items.slice(0, 6).map((it) => (
            <div key={it.id} className="flex items-center justify-between text-sm">
              <span className="truncate">{it.name}</span>
              <span className="font-medium">{formatCompactCurrency(it.amount)}</span>
            </div>
          ))
        ) : (
          <p className="py-4 text-center text-xs text-muted-foreground">Nothing here.</p>
        )}
      </CardContent>
    </Card>
  );
}

export default function ReportsPage() {
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: () => api.get<Forecast>("/reports/forecast") });
  const insights = useQuery({ queryKey: ["insights"], queryFn: () => api.get<Insights>("/dashboard/insights") });

  const f = forecast.data;
  return (
    <PageContainer>
      <PageHeader title="Reports & Forecast" description="Understand where your revenue is heading." />

      {forecast.isLoading || !f ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard label="Open pipeline" value={formatCompactCurrency(f.open_value)} icon={TrendingUp} hint={`${f.open_count} deals`} />
          <StatCard label="Weighted forecast" value={formatCompactCurrency(f.weighted_value)} icon={TrendingUp} />
          <StatCard label="Won revenue" value={formatCompactCurrency(f.won_value)} icon={CalendarCheck} hint={`${f.won_count} deals`} />
          <StatCard label="Win rate" value={`${f.win_rate}%`} icon={TrendingUp} />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <InsightList title="Closing this month" icon={CalendarCheck} items={insights.data?.closing_this_month} />
        <InsightList title="Stalled deals" icon={Clock} items={insights.data?.stalled} />
        <InsightList title="At risk" icon={AlertTriangle} items={insights.data?.at_risk} />
      </div>

      {!forecast.isLoading && f && f.open_count === 0 && f.won_count === 0 && (
        <EmptyState icon={TrendingUp} title="No pipeline data yet" description="Create opportunities to see forecasts and insights." />
      )}
    </PageContainer>
  );
}
