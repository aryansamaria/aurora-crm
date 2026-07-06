"use client";

import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Trophy, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import { PageContainer } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { Opportunity } from "@/lib/types";

export default function OpportunityDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const { data: o, isLoading } = useQuery({ queryKey: ["/opportunities", id], queryFn: () => api.get<Opportunity>(`/opportunities/${id}`) });

  async function act(action: "win" | "lose" | "reopen") {
    await api.post(`/opportunities/${id}/${action}`, action === "win" ? { win_reason: "Closed by user" } : {});
    toast.success(`Deal ${action === "reopen" ? "reopened" : action + (action === "win" ? "!" : "")}`);
    qc.invalidateQueries({ queryKey: ["/opportunities", id] });
  }

  if (isLoading || !o) return <PageContainer><Skeleton className="h-64 w-full rounded-xl" /></PageContainer>;

  return (
    <PageContainer>
      <Button variant="ghost" size="sm" onClick={() => router.back()} className="-ml-2 w-fit"><ArrowLeft className="size-4" /> Back</Button>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">{o.name}</h1>
            <Badge variant={o.status === "won" ? "success" : o.status === "lost" ? "destructive" : "default"} className="capitalize">{o.status}</Badge>
          </div>
          <p className="mt-1 text-3xl font-bold">{formatCurrency(o.amount, o.currency)}</p>
        </div>
        {o.status === "open" ? (
          <div className="flex gap-2">
            <Button onClick={() => act("win")}><Trophy className="size-4" /> Mark won</Button>
            <Button variant="outline" onClick={() => act("lose")}><XCircle className="size-4" /> Mark lost</Button>
          </div>
        ) : (
          <Button variant="outline" onClick={() => act("reopen")}>Reopen</Button>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card><CardHeader className="pb-2"><CardTitle className="text-sm text-muted-foreground">Probability</CardTitle></CardHeader><CardContent><p className="text-2xl font-semibold">{o.probability}%</p></CardContent></Card>
        <Card><CardHeader className="pb-2"><CardTitle className="text-sm text-muted-foreground">Weighted value</CardTitle></CardHeader><CardContent><p className="text-2xl font-semibold">{formatCurrency(o.expected_revenue, o.currency)}</p></CardContent></Card>
        <Card><CardHeader className="pb-2"><CardTitle className="text-sm text-muted-foreground">Close date</CardTitle></CardHeader><CardContent><p className="text-2xl font-semibold">{o.expected_close_date ? new Date(o.expected_close_date).toLocaleDateString() : "—"}</p></CardContent></Card>
      </div>
    </PageContainer>
  );
}
