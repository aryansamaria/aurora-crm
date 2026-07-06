"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Mail, Phone, Briefcase, Send } from "lucide-react";
import { api } from "@/lib/api";
import { relativeTime } from "@/lib/utils";
import { PageContainer } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import type { Contact } from "@/lib/types";

interface TimelineItem { kind: string; id: string; timestamp: string; title: string; body: string | null }

export default function ContactDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const [note, setNote] = React.useState("");

  const contact = useQuery({ queryKey: ["/contacts", id], queryFn: () => api.get<Contact>(`/contacts/${id}`) });
  const timeline = useQuery({ queryKey: ["/contacts", id, "timeline"], queryFn: () => api.get<TimelineItem[]>(`/contacts/${id}/timeline`) });

  async function addNote() {
    if (!note.trim()) return;
    await api.post("/notes", { body: note, related_type: "contact", related_id: id });
    setNote("");
    toast.success("Note added");
    qc.invalidateQueries({ queryKey: ["/contacts", id, "timeline"] });
  }

  const c = contact.data;
  if (contact.isLoading || !c) return <PageContainer><Skeleton className="h-64 w-full rounded-xl" /></PageContainer>;

  return (
    <PageContainer>
      <Button variant="ghost" size="sm" onClick={() => router.back()} className="-ml-2 w-fit"><ArrowLeft className="size-4" /> Back</Button>

      <div className="flex items-center gap-4">
        <Avatar name={c.full_name || c.first_name} size="lg" />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{c.full_name || c.first_name}</h1>
          <p className="text-sm text-muted-foreground">{c.job_title || "Contact"}</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Details</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {c.email && <div className="flex items-center gap-2"><Mail className="size-4 text-muted-foreground" /> {c.email}</div>}
            {c.phone && <div className="flex items-center gap-2"><Phone className="size-4 text-muted-foreground" /> {c.phone}</div>}
            {c.job_title && <div className="flex items-center gap-2"><Briefcase className="size-4 text-muted-foreground" /> {c.job_title}</div>}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Timeline</CardTitle></CardHeader>
          <CardContent>
            <div className="mb-4 flex gap-2">
              <Textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note…" className="min-h-[40px] flex-1" />
              <Button onClick={addNote} size="icon" className="h-auto"><Send className="size-4" /></Button>
            </div>
            <div className="space-y-4">
              {timeline.data?.length ? (
                timeline.data.map((t) => (
                  <div key={`${t.kind}-${t.id}`} className="relative border-l-2 border-border pl-4">
                    <div className="absolute -left-[5px] top-1.5 size-2 rounded-full bg-primary" />
                    <p className="text-sm font-medium">{t.title}</p>
                    {t.body && <p className="text-sm text-muted-foreground">{t.body}</p>}
                    <p className="text-xs text-muted-foreground/70">{relativeTime(t.timestamp)}</p>
                  </div>
                ))
              ) : (
                <p className="py-6 text-center text-sm text-muted-foreground">No activity yet.</p>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}
