"use client";

import { Target } from "lucide-react";
import { ResourceList, type Column } from "@/components/resource-list";
import { Badge } from "@/components/ui/badge";
import { formatCurrency } from "@/lib/utils";
import type { Opportunity } from "@/lib/types";

const STATUS: Record<string, "default" | "success" | "destructive"> = {
  open: "default", won: "success", lost: "destructive",
};

const columns: Column<Opportunity>[] = [
  { key: "name", header: "Deal", render: (o) => <span className="font-medium">{o.name}</span> },
  { key: "amount", header: "Amount", render: (o) => formatCurrency(o.amount, o.currency), className: "text-right" },
  { key: "probability", header: "Probability", render: (o) => `${o.probability}%` },
  { key: "expected_revenue", header: "Weighted", render: (o) => formatCurrency(o.expected_revenue, o.currency), className: "text-right" },
  { key: "status", header: "Status", render: (o) => <Badge variant={STATUS[o.status]} className="capitalize">{o.status}</Badge> },
  { key: "expected_close_date", header: "Close date", render: (o) => o.expected_close_date ? new Date(o.expected_close_date).toLocaleDateString() : "—" },
];

export default function OpportunitiesPage() {
  return (
    <ResourceList<Opportunity>
      title="Opportunities"
      description="Every deal in flight."
      endpoint="/opportunities"
      icon={Target}
      columns={columns}
      searchPlaceholder="Search deals…"
      rowHref={(o) => `/opportunities/${o.id}`}
    />
  );
}
