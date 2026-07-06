"use client";

import { Building2 } from "lucide-react";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import type { Company } from "@/lib/types";

const columns: Column<Company>[] = [
  {
    key: "name",
    header: "Company",
    render: (c) => (
      <div className="flex items-center gap-2.5">
        <div className="flex size-8 items-center justify-center rounded-lg bg-secondary text-xs font-semibold uppercase text-muted-foreground">
          {c.name.slice(0, 2)}
        </div>
        <span className="font-medium">{c.name}</span>
      </div>
    ),
  },
  { key: "industry", header: "Industry", render: (c) => c.industry || "—" },
  { key: "domain", header: "Domain", render: (c) => c.domain || c.website || "—" },
  { key: "city", header: "Location", render: (c) => [c.city, c.country].filter(Boolean).join(", ") || "—" },
];

const fields: FormField[] = [
  { name: "name", label: "Company name", required: true, colSpan: 2 },
  { name: "domain", label: "Domain", placeholder: "acme.com" },
  { name: "industry", label: "Industry" },
  { name: "phone", label: "Phone" },
  { name: "city", label: "City" },
];

export default function CompaniesPage() {
  return (
    <ResourceList<Company>
      title="Companies"
      description="Accounts and organizations."
      endpoint="/companies"
      icon={Building2}
      columns={columns}
      searchPlaceholder="Search companies…"
      createFields={fields}
      rowHref={(c) => `/companies/${c.id}`}
    />
  );
}
