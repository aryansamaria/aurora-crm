"use client";

import { Users } from "lucide-react";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import { Avatar } from "@/components/ui/avatar";
import type { Contact } from "@/lib/types";

const columns: Column<Contact>[] = [
  {
    key: "name",
    header: "Name",
    render: (c) => (
      <div className="flex items-center gap-2.5">
        <Avatar name={c.full_name || c.first_name} size="sm" />
        <span className="font-medium">{c.full_name || c.first_name}</span>
      </div>
    ),
  },
  { key: "email", header: "Email", render: (c) => c.email || "—" },
  { key: "job_title", header: "Title", render: (c) => c.job_title || "—" },
  { key: "phone", header: "Phone", render: (c) => c.phone || "—" },
];

const fields: FormField[] = [
  { name: "first_name", label: "First name", required: true },
  { name: "last_name", label: "Last name" },
  { name: "email", label: "Email", type: "email", colSpan: 2 },
  { name: "phone", label: "Phone" },
  { name: "job_title", label: "Job title" },
];

export default function ContactsPage() {
  return (
    <ResourceList<Contact>
      title="Contacts"
      description="Everyone you do business with."
      endpoint="/contacts"
      icon={Users}
      columns={columns}
      searchPlaceholder="Search contacts…"
      createFields={fields}
      rowHref={(c) => `/contacts/${c.id}`}
    />
  );
}
