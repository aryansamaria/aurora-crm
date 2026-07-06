"use client";

import { UserPlus } from "lucide-react";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import { Badge } from "@/components/ui/badge";
import { formatCurrency } from "@/lib/utils";
import type { Lead } from "@/lib/types";

const STATUS_VARIANT: Record<string, "default" | "success" | "warning" | "muted" | "secondary"> = {
  new: "secondary", contacted: "default", qualified: "success", unqualified: "muted", converted: "success",
};

const columns: Column<Lead>[] = [
  { key: "title", header: "Lead", render: (l) => <span className="font-medium">{l.title}</span> },
  { key: "email", header: "Contact", render: (l) => l.email || l.company_name || "—" },
  { key: "status", header: "Status", render: (l) => <Badge variant={STATUS_VARIANT[l.status]} className="capitalize">{l.status}</Badge> },
  { key: "score", header: "Score", render: (l) => (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-secondary">
        <div className="h-full rounded-full bg-primary" style={{ width: `${l.score}%` }} />
      </div>
      <span className="text-xs text-muted-foreground">{l.score}</span>
    </div>
  ) },
  { key: "estimated_value", header: "Value", render: (l) => formatCurrency(l.estimated_value, l.currency), className: "text-right" },
  { key: "priority", header: "Priority", render: (l) => <span className="capitalize text-muted-foreground">{l.priority}</span> },
];

const fields: FormField[] = [
  { name: "title", label: "Lead title", required: true, colSpan: 2, placeholder: "Website inquiry — Acme" },
  { name: "first_name", label: "First name" },
  { name: "last_name", label: "Last name" },
  { name: "email", label: "Email", type: "email" },
  { name: "company_name", label: "Company" },
  { name: "estimated_value", label: "Estimated value", type: "number" },
  { name: "source", label: "Source", type: "select", options: [
    { value: "website", label: "Website" }, { value: "referral", label: "Referral" },
    { value: "cold_call", label: "Cold call" }, { value: "email_campaign", label: "Email campaign" },
    { value: "social", label: "Social" }, { value: "event", label: "Event" }, { value: "other", label: "Other" },
  ] },
  { name: "priority", label: "Priority", type: "select", options: [
    { value: "low", label: "Low" }, { value: "medium", label: "Medium" },
    { value: "high", label: "High" }, { value: "urgent", label: "Urgent" },
  ] },
];

export default function LeadsPage() {
  return (
    <ResourceList<Lead>
      title="Leads"
      description="Capture and qualify new prospects."
      endpoint="/leads"
      icon={UserPlus}
      columns={columns}
      searchPlaceholder="Search leads…"
      createFields={fields}
      rowHref={(l) => `/leads/${l.id}`}
      transformCreate={(v) => ({
        ...v,
        estimated_value: v.estimated_value ? Number(v.estimated_value) : 0,
        source: v.source || "other",
        priority: v.priority || "medium",
      })}
    />
  );
}
