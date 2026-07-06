"use client";

import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Globe, MapPin, Phone } from "lucide-react";
import { api } from "@/lib/api";
import { PageContainer } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Company, Contact, Page } from "@/lib/types";

export default function CompanyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const company = useQuery({ queryKey: ["/companies", id], queryFn: () => api.get<Company>(`/companies/${id}`) });
  const contacts = useQuery({ queryKey: ["/companies", id, "contacts"], queryFn: () => api.get<Page<Contact>>(`/companies/${id}/contacts`) });

  const c = company.data;
  if (company.isLoading || !c) return <PageContainer><Skeleton className="h-64 w-full rounded-xl" /></PageContainer>;

  return (
    <PageContainer>
      <Button variant="ghost" size="sm" onClick={() => router.back()} className="-ml-2 w-fit"><ArrowLeft className="size-4" /> Back</Button>
      <div className="flex items-center gap-4">
        <div className="flex size-14 items-center justify-center rounded-xl bg-secondary text-lg font-semibold uppercase text-muted-foreground">{c.name.slice(0, 2)}</div>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{c.name}</h1>
          <p className="text-sm text-muted-foreground">{c.industry || "Company"}</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Details</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {(c.domain || c.website) && <div className="flex items-center gap-2"><Globe className="size-4 text-muted-foreground" /> {c.domain || c.website}</div>}
            {c.phone && <div className="flex items-center gap-2"><Phone className="size-4 text-muted-foreground" /> {c.phone}</div>}
            {(c.city || c.country) && <div className="flex items-center gap-2"><MapPin className="size-4 text-muted-foreground" /> {[c.city, c.country].filter(Boolean).join(", ")}</div>}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Contacts</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {contacts.data?.items.length ? (
              contacts.data.items.map((ct) => (
                <button key={ct.id} onClick={() => router.push(`/contacts/${ct.id}`)} className="flex w-full items-center gap-3 rounded-lg p-2 text-left hover:bg-secondary">
                  <Avatar name={ct.full_name || ct.first_name} size="sm" />
                  <div>
                    <p className="text-sm font-medium">{ct.full_name || ct.first_name}</p>
                    <p className="text-xs text-muted-foreground">{ct.email || ct.job_title || "—"}</p>
                  </div>
                </button>
              ))
            ) : (
              <p className="py-6 text-center text-sm text-muted-foreground">No contacts linked yet.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}
