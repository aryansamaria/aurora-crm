"use client";

import { Workflow } from "lucide-react";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import { Badge } from "@/components/ui/badge";

interface Automation {
  id: string;
  name: string;
  entity_type: string;
  trigger: string;
  is_active: boolean;
  run_count: number;
}

const columns: Column<Automation>[] = [
  { key: "name", header: "Workflow", render: (w) => <span className="font-medium">{w.name}</span> },
  { key: "entity_type", header: "Object", render: (w) => <span className="capitalize text-muted-foreground">{w.entity_type}</span> },
  { key: "trigger", header: "Trigger", render: (w) => <Badge variant="secondary">{w.trigger.replace(/_/g, " ")}</Badge> },
  { key: "run_count", header: "Runs", render: (w) => w.run_count },
  { key: "is_active", header: "Status", render: (w) => <Badge variant={w.is_active ? "success" : "muted"}>{w.is_active ? "Active" : "Paused"}</Badge> },
];

const fields: FormField[] = [
  { name: "name", label: "Workflow name", required: true, colSpan: 2, placeholder: "Notify owner on new lead" },
  { name: "entity_type", label: "Object", type: "select", required: true, options: [
    { value: "lead", label: "Lead" }, { value: "contact", label: "Contact" },
    { value: "opportunity", label: "Opportunity" }, { value: "company", label: "Company" },
  ] },
  { name: "trigger", label: "Trigger", type: "select", required: true, options: [
    { value: "record_created", label: "Record created" },
    { value: "record_updated", label: "Record updated" },
    { value: "stage_changed", label: "Stage changed" },
  ] },
];

export default function AutomationsPage() {
  return (
    <ResourceList<Automation>
      title="Automations"
      description="Trigger-condition-action workflows that run on autopilot."
      endpoint="/workflows"
      icon={Workflow}
      columns={columns}
      searchPlaceholder="Search workflows…"
      createFields={fields}
      transformCreate={(v) => ({
        name: v.name,
        entity_type: v.entity_type || "lead",
        trigger: v.trigger || "record_created",
        conditions: [],
        actions: [{ type: "create_notification", config: { title: `${v.name} fired` } }],
        is_active: true,
      })}
    />
  );
}
