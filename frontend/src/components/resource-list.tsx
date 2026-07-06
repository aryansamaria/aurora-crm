"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Plus, Search, ChevronLeft, ChevronRight, Trash2, MoreHorizontal } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { PageContainer, PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/empty-state";
import { Dialog } from "@/components/ui/dialog";
import { Dropdown, DropdownItem } from "@/components/ui/dropdown";
import type { Page } from "@/lib/types";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => React.ReactNode;
  className?: string;
}

export interface FormField {
  name: string;
  label: string;
  type?: "text" | "email" | "number" | "select" | "textarea";
  required?: boolean;
  placeholder?: string;
  options?: { value: string; label: string }[];
  colSpan?: 1 | 2;
}

interface ResourceListProps<T> {
  title: string;
  description?: string;
  endpoint: string;
  columns: Column<T>[];
  icon?: React.ElementType;
  searchPlaceholder?: string;
  createTitle?: string;
  createFields?: FormField[];
  transformCreate?: (values: Record<string, string>) => Record<string, unknown>;
  rowHref?: (row: T) => string;
  emptyTitle?: string;
  autoNew?: boolean;
}

export function ResourceList<T extends { id: string }>({
  title,
  description,
  endpoint,
  columns,
  icon,
  searchPlaceholder = "Search…",
  createTitle,
  createFields,
  transformCreate,
  rowHref,
  emptyTitle,
  autoNew,
}: ResourceListProps<T>) {
  const qc = useQueryClient();
  const router = useRouter();
  const [page, setPage] = React.useState(1);
  const [search, setSearch] = React.useState("");
  const [debounced, setDebounced] = React.useState("");
  const [createOpen, setCreateOpen] = React.useState(!!autoNew);
  const [form, setForm] = React.useState<Record<string, string>>({});
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    const t = setTimeout(() => setDebounced(search), 250);
    return () => clearTimeout(t);
  }, [search]);

  const { data, isLoading } = useQuery({
    queryKey: [endpoint, page, debounced],
    queryFn: () => api.get<Page<T>>(endpoint, { page, page_size: 25, q: debounced || undefined }),
  });

  async function submitCreate(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const body = transformCreate ? transformCreate(form) : form;
      await api.post(endpoint, body);
      toast.success(`${title.replace(/s$/, "")} created`);
      setCreateOpen(false);
      setForm({});
      qc.invalidateQueries({ queryKey: [endpoint] });
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.delete(`${endpoint}/${id}`);
      toast.success("Deleted");
      qc.invalidateQueries({ queryKey: [endpoint] });
    } catch {
      toast.error("Could not delete");
    }
  }

  const items = data?.items ?? [];
  const meta = data?.meta;

  return (
    <PageContainer>
      <PageHeader title={title} description={description}>
        {createFields && (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="size-4" /> {createTitle ?? `New ${title.replace(/s$/, "").toLowerCase()}`}
          </Button>
        )}
      </PageHeader>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={searchPlaceholder} className="pl-9" />
      </div>

      <div className="overflow-hidden rounded-xl border border-border bg-card">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-secondary/40 text-left text-xs uppercase tracking-wider text-muted-foreground">
              {columns.map((c) => (
                <th key={c.key} className={cn("px-4 py-2.5 font-medium", c.className)}>{c.header}</th>
              ))}
              <th className="w-10 px-4 py-2.5" />
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              Array.from({ length: 6 }).map((_, i) => (
                <tr key={i} className="border-b border-border">
                  {columns.map((c) => <td key={c.key} className="px-4 py-3"><Skeleton className="h-4 w-24" /></td>)}
                  <td />
                </tr>
              ))
            ) : items.length ? (
              items.map((row) => (
                <tr
                  key={row.id}
                  className={cn("group border-b border-border last:border-0 transition-colors hover:bg-secondary/40", rowHref && "cursor-pointer")}
                  onClick={rowHref ? () => router.push(rowHref(row)) : undefined}
                >
                  {columns.map((c) => (
                    <td key={c.key} className={cn("px-4 py-3", c.className)}>
                      {c.render ? c.render(row) : String((row as Record<string, unknown>)[c.key] ?? "—")}
                    </td>
                  ))}
                  <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                    <Dropdown trigger={<button className="rounded p-1 opacity-0 group-hover:opacity-100 hover:bg-secondary"><MoreHorizontal className="size-4 text-muted-foreground" /></button>}>
                      <DropdownItem destructive onClick={() => remove(row.id)}><Trash2 /> Delete</DropdownItem>
                    </Dropdown>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={columns.length + 1} className="p-0">
                  <EmptyState
                    icon={icon}
                    title={emptyTitle ?? `No ${title.toLowerCase()} yet`}
                    description={createFields ? "Create your first record to get started." : undefined}
                    action={createFields && <Button onClick={() => setCreateOpen(true)}><Plus className="size-4" /> {createTitle ?? "Create"}</Button>}
                    className="border-0"
                  />
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {meta && meta.total > 0 && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>{meta.total} total • page {meta.page} of {meta.total_pages}</span>
          <div className="flex gap-1">
            <Button variant="outline" size="icon" disabled={!meta.has_prev} onClick={() => setPage((p) => p - 1)}><ChevronLeft className="size-4" /></Button>
            <Button variant="outline" size="icon" disabled={!meta.has_next} onClick={() => setPage((p) => p + 1)}><ChevronRight className="size-4" /></Button>
          </div>
        </div>
      )}

      {createFields && (
        <Dialog open={createOpen} onClose={() => setCreateOpen(false)} title={createTitle ?? `New ${title.replace(/s$/, "")}`}>
          <form onSubmit={submitCreate} className="grid grid-cols-2 gap-3">
            {createFields.map((f) => (
              <div key={f.name} className={cn("space-y-1.5", f.colSpan === 2 ? "col-span-2" : "col-span-2 sm:col-span-1")}>
                <Label htmlFor={f.name}>{f.label}{f.required && <span className="text-destructive"> *</span>}</Label>
                {f.type === "select" ? (
                  <select
                    id={f.name}
                    required={f.required}
                    value={form[f.name] ?? ""}
                    onChange={(e) => setForm((s) => ({ ...s, [f.name]: e.target.value }))}
                    className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  >
                    <option value="">Select…</option>
                    {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                ) : f.type === "textarea" ? (
                  <textarea
                    id={f.name}
                    value={form[f.name] ?? ""}
                    onChange={(e) => setForm((s) => ({ ...s, [f.name]: e.target.value }))}
                    className="min-h-[72px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                ) : (
                  <Input
                    id={f.name}
                    type={f.type ?? "text"}
                    required={f.required}
                    placeholder={f.placeholder}
                    value={form[f.name] ?? ""}
                    onChange={(e) => setForm((s) => ({ ...s, [f.name]: e.target.value }))}
                  />
                )}
              </div>
            ))}
            <div className="col-span-2 mt-2 flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button>
              <Button type="submit" loading={saving}>Create</Button>
            </div>
          </form>
        </Dialog>
      )}
    </PageContainer>
  );
}
