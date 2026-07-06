"use client";

import { CalendarClock, Phone, Users, Mail, CheckSquare } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { Activity } from "@/lib/types";

const TYPE_ICON: Record<string, React.ElementType> = { call: Phone, meeting: Users, email: Mail, task: CheckSquare };
const STATUS: Record<string, "default" | "success" | "warning" | "muted"> = {
  planned: "default", done: "success", overdue: "warning", cancelled: "muted",
};

function ActivityRow() {
  const qc = useQueryClient();
  const columns: Column<Activity>[] = [
    {
      key: "subject",
      header: "Activity",
      render: (a) => {
        const Icon = TYPE_ICON[a.type] ?? CalendarClock;
        return (
          <div className="flex items-center gap-2.5">
            <div className="flex size-7 items-center justify-center rounded-md bg-secondary text-muted-foreground"><Icon className="size-3.5" /></div>
            <span className="font-medium">{a.subject}</span>
          </div>
        );
      },
    },
    { key: "type", header: "Type", render: (a) => <span className="capitalize text-muted-foreground">{a.type}</span> },
    { key: "due_at", header: "Due", render: (a) => (a.due_at ? new Date(a.due_at).toLocaleString() : "—") },
    { key: "status", header: "Status", render: (a) => <Badge variant={STATUS[a.status]} className="capitalize">{a.status}</Badge> },
    {
      key: "actions",
      header: "",
      render: (a) =>
        a.status !== "done" ? (
          <Button
            size="sm"
            variant="outline"
            onClick={async (e) => {
              e.stopPropagation();
              await api.post(`/activities/${a.id}/complete`);
              toast.success("Marked complete");
              qc.invalidateQueries({ queryKey: ["/activities"] });
            }}
          >
            Complete
          </Button>
        ) : null,
    },
  ];

  const fields: FormField[] = [
    { name: "subject", label: "Subject", required: true, colSpan: 2 },
    { name: "type", label: "Type", type: "select", required: true, options: [
      { value: "call", label: "Call" }, { value: "meeting", label: "Meeting" },
      { value: "email", label: "Email" }, { value: "task", label: "Task" },
    ] },
    { name: "priority", label: "Priority", type: "select", options: [
      { value: "low", label: "Low" }, { value: "medium", label: "Medium" }, { value: "high", label: "High" },
    ] },
    { name: "due_at", label: "Due date/time", type: "text", placeholder: "2026-08-01T14:00", colSpan: 2 },
    { name: "notes", label: "Notes", type: "textarea", colSpan: 2 },
  ];

  return (
    <ResourceList<Activity>
      title="Activities"
      description="Calls, meetings, emails, and tasks."
      endpoint="/activities"
      icon={CalendarClock}
      columns={columns}
      searchPlaceholder="Search activities…"
      createFields={fields}
      transformCreate={(v) => ({
        subject: v.subject,
        type: v.type || "task",
        priority: v.priority || "medium",
        notes: v.notes || undefined,
        due_at: v.due_at || undefined,
      })}
    />
  );
}

export default function ActivitiesPage() {
  return <ActivityRow />;
}
