"use client";

import { Package } from "lucide-react";
import { ResourceList, type Column, type FormField } from "@/components/resource-list";
import { Badge } from "@/components/ui/badge";
import { formatCurrency } from "@/lib/utils";

interface Product {
  id: string;
  name: string;
  sku: string | null;
  unit_price: string;
  currency: string;
  category: string | null;
  is_active: boolean;
}

const columns: Column<Product>[] = [
  { key: "name", header: "Product", render: (p) => <span className="font-medium">{p.name}</span> },
  { key: "sku", header: "SKU", render: (p) => p.sku || "—" },
  { key: "category", header: "Category", render: (p) => p.category || "—" },
  { key: "unit_price", header: "Unit price", render: (p) => formatCurrency(p.unit_price, p.currency), className: "text-right" },
  { key: "is_active", header: "Status", render: (p) => <Badge variant={p.is_active ? "success" : "muted"}>{p.is_active ? "Active" : "Inactive"}</Badge> },
];

const fields: FormField[] = [
  { name: "name", label: "Product name", required: true, colSpan: 2 },
  { name: "sku", label: "SKU" },
  { name: "category", label: "Category" },
  { name: "unit_price", label: "Unit price", type: "number", required: true },
  { name: "tax_rate", label: "Tax rate %", type: "number" },
];

export default function ProductsPage() {
  return (
    <ResourceList<Product>
      title="Products"
      description="Your catalog and price list."
      endpoint="/products"
      icon={Package}
      columns={columns}
      searchPlaceholder="Search products…"
      createFields={fields}
      transformCreate={(v) => ({
        name: v.name,
        sku: v.sku || undefined,
        category: v.category || undefined,
        unit_price: v.unit_price ? Number(v.unit_price) : 0,
        tax_rate: v.tax_rate ? Number(v.tax_rate) : 0,
      })}
    />
  );
}
