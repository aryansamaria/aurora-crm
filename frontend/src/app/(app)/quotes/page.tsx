"use client";

import { FileText } from "lucide-react";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import { Badge } from "@/components/ui/badge";
import { formatCurrency } from "@/lib/utils";

interface Quote {
  id: string;
  number: string;
  title: string;
  status: string;
  currency: string;
  grand_total: string;
}

const STATUS: Record<string, "default" | "success" | "destructive" | "muted" | "secondary"> = {
  draft: "secondary", sent: "default", accepted: "success", declined: "destructive", expired: "muted",
};

const columns: Column<Quote>[] = [
  { key: "number", header: "Quote #", render: (q) => <span className="font-mono text-xs">{q.number}</span> },
  { key: "title", header: "Title", render: (q) => <span className="font-medium">{q.title}</span> },
  { key: "status", header: "Status", render: (q) => <Badge variant={STATUS[q.status]} className="capitalize">{q.status}</Badge> },
  { key: "grand_total", header: "Total", render: (q) => formatCurrency(q.grand_total, q.currency), className: "text-right" },
];

const fields: FormField[] = [
  { name: "title", label: "Quote title", required: true, colSpan: 2, placeholder: "Q3 Enterprise Proposal" },
  { name: "notes", label: "Notes", type: "textarea", colSpan: 2 },
];

export default function QuotesPage() {
  return (
    <ResourceList<Quote>
      title="Quotes"
      description="Proposals and pricing documents."
      endpoint="/quotes"
      icon={FileText}
      columns={columns}
      searchPlaceholder="Search quotes…"
      createFields={fields}
      transformCreate={(v) => ({ title: v.title, notes: v.notes || undefined, items: [] })}
    />
  );
}
