"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import type { Organization } from "@/lib/types";

const CURRENCIES = ["USD", "EUR", "GBP", "INR", "AUD", "CAD", "JPY"];

export default function OrganizationSettingsPage() {
  const qc = useQueryClient();
  const { hasPermission } = useAuth();
  const canManage = hasPermission("org:manage");
  const org = useQuery({ queryKey: ["org", "current"], queryFn: () => api.get<Organization>("/organizations/current") });

  const [form, setForm] = React.useState({ name: "", default_currency: "USD", timezone: "UTC", primary_color: "#6366F1" });
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    if (org.data) setForm({
      name: org.data.name,
      default_currency: org.data.default_currency,
      timezone: org.data.timezone,
      primary_color: org.data.primary_color,
    });
  }, [org.data]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch("/organizations/current", form);
      toast.success("Organization updated");
      qc.invalidateQueries();
    } catch {
      toast.error("Could not update organization");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="max-w-2xl">
      <CardHeader><CardTitle>Organization</CardTitle><CardDescription>Workspace name, branding, and defaults.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={save} className="space-y-4">
          <div className="space-y-2"><Label>Name</Label><Input value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} disabled={!canManage} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <Label>Default currency</Label>
              <select value={form.default_currency} onChange={(e) => setForm((f) => ({ ...f, default_currency: e.target.value }))} disabled={!canManage} className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
                {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
            <div className="space-y-2"><Label>Timezone</Label><Input value={form.timezone} onChange={(e) => setForm((f) => ({ ...f, timezone: e.target.value }))} disabled={!canManage} /></div>
          </div>
          <div className="space-y-2">
            <Label>Brand color</Label>
            <div className="flex items-center gap-2">
              <input type="color" value={form.primary_color} onChange={(e) => setForm((f) => ({ ...f, primary_color: e.target.value }))} disabled={!canManage} className="h-9 w-14 cursor-pointer rounded border border-input bg-background" />
              <Input value={form.primary_color} onChange={(e) => setForm((f) => ({ ...f, primary_color: e.target.value }))} disabled={!canManage} className="w-32" />
            </div>
          </div>
          {canManage && <Button type="submit" loading={saving}>Save changes</Button>}
          {!canManage && <p className="text-sm text-muted-foreground">You need the “org:manage” permission to edit these settings.</p>}
        </form>
      </CardContent>
    </Card>
  );
}
