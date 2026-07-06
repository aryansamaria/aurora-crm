"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Sparkles, GitMerge } from "lucide-react";
import { api } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import { PageContainer } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { Lead } from "@/lib/types";

function Field({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-sm">{value || "—"}</p>
    </div>
  );
}

export default function LeadDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const { data: lead, isLoading } = useQuery({ queryKey: ["/leads", id], queryFn: () => api.get<Lead>(`/leads/${id}`) });

  async function rescore() {
    await api.post(`/leads/${id}/score`);
    toast.success("Lead re-scored");
    qc.invalidateQueries({ queryKey: ["/leads", id] });
  }

  async function convert() {
    try {
      const res = await api.post<{ contact_id: string; opportunity_id: string | null }>(`/leads/${id}/convert`, { create_opportunity: true, create_company: true });
      toast.success("Lead converted!");
      if (res.opportunity_id) router.push(`/opportunities/${res.opportunity_id}`);
      else router.push(`/contacts/${res.contact_id}`);
    } catch {
      toast.error("Could not convert lead");
    }
  }

  if (isLoading || !lead) {
    return <PageContainer><Skeleton className="h-64 w-full rounded-xl" /></PageContainer>;
  }

  const converted = !!lead.converted_at;

  return (
    <PageContainer>
      <Button variant="ghost" size="sm" onClick={() => router.back()} className="-ml-2 w-fit"><ArrowLeft className="size-4" /> Back</Button>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">{lead.title}</h1>
            <Badge variant={converted ? "success" : "default"} className="capitalize">{lead.status}</Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{lead.company_name || "No company"}</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={rescore}><Sparkles className="size-4" /> Re-score</Button>
          {!converted && <Button onClick={convert}><GitMerge className="size-4" /> Convert</Button>}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Details</CardTitle></CardHeader>
          <CardContent className="grid grid-cols-2 gap-4">
            <Field label="Contact" value={[lead.first_name, lead.last_name].filter(Boolean).join(" ")} />
            <Field label="Email" value={lead.email} />
            <Field label="Phone" value={lead.phone} />
            <Field label="Job title" value={lead.job_title} />
            <Field label="Source" value={<span className="capitalize">{lead.source.replace(/_/g, " ")}</span>} />
            <Field label="Priority" value={<span className="capitalize">{lead.priority}</span>} />
            <Field label="Estimated value" value={formatCurrency(lead.estimated_value, lead.currency)} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Lead score</CardTitle></CardHeader>
          <CardContent>
            <div className="flex items-end gap-2">
              <span className="text-4xl font-bold">{lead.score}</span>
              <span className="mb-1 text-sm text-muted-foreground">/ 100</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-secondary">
              <div className="h-full rounded-full bg-primary" style={{ width: `${lead.score}%` }} />
            </div>
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}
