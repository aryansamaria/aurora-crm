"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { createPortal } from "react-dom";
import { AnimatePresence, motion } from "framer-motion";
import { Search, Users, Building2, Target, UserPlus, LayoutDashboard, ArrowRight } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

interface SearchResults {
  leads: { id: string; label: string }[];
  contacts: { id: string; label: string }[];
  companies: { id: string; label: string }[];
  opportunities: { id: string; label: string }[];
}

const QUICK = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Pipeline", href: "/pipeline", icon: Target },
  { label: "New lead", href: "/leads?new=1", icon: UserPlus },
  { label: "Contacts", href: "/contacts", icon: Users },
  { label: "Companies", href: "/companies", icon: Building2 },
];

export function CommandPalette() {
  const router = useRouter();
  const [open, setOpen] = React.useState(false);
  const [query, setQuery] = React.useState("");
  const [results, setResults] = React.useState<SearchResults | null>(null);
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => setMounted(true), []);

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  React.useEffect(() => {
    if (!query.trim()) return setResults(null);
    const t = setTimeout(() => {
      api.get<SearchResults>("/search", { q: query }).then(setResults).catch(() => setResults(null));
    }, 180);
    return () => clearTimeout(t);
  }, [query]);

  function go(href: string) {
    setOpen(false);
    setQuery("");
    router.push(href);
  }

  if (!mounted) return null;

  const groups: { key: keyof SearchResults; label: string; icon: React.ElementType; base: string }[] = [
    { key: "leads", label: "Leads", icon: UserPlus, base: "/leads" },
    { key: "opportunities", label: "Opportunities", icon: Target, base: "/opportunities" },
    { key: "contacts", label: "Contacts", icon: Users, base: "/contacts" },
    { key: "companies", label: "Companies", icon: Building2, base: "/companies" },
  ];

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="flex h-9 w-full max-w-xs items-center gap-2 rounded-lg border border-border bg-secondary/50 px-3 text-sm text-muted-foreground transition-colors hover:bg-secondary"
      >
        <Search className="size-4" />
        <span className="flex-1 text-left">Search…</span>
        <kbd className="rounded border border-border bg-background px-1.5 py-0.5 text-[10px] font-medium">⌘K</kbd>
      </button>

      {createPortal(
        <AnimatePresence>
          {open && (
            <div className="fixed inset-0 z-[60] flex items-start justify-center p-4 pt-[15vh]">
              <motion.div
                className="absolute inset-0 bg-black/40 backdrop-blur-sm"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setOpen(false)}
              />
              <motion.div
                className="relative z-10 w-full max-w-xl overflow-hidden rounded-2xl border border-border bg-popover shadow-pop"
                initial={{ opacity: 0, scale: 0.98, y: -8 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.98, y: -8 }}
                transition={{ duration: 0.15 }}
              >
                <div className="flex items-center gap-3 border-b border-border px-4">
                  <Search className="size-4 text-muted-foreground" />
                  <input
                    autoFocus
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search leads, contacts, companies, deals…"
                    className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
                  />
                </div>
                <div className="max-h-[50vh] overflow-y-auto p-2">
                  {!query.trim() && (
                    <div>
                      <p className="px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Quick actions</p>
                      {QUICK.map((q) => (
                        <button key={q.label} onClick={() => go(q.href)} className="flex w-full items-center gap-3 rounded-lg px-2 py-2 text-sm hover:bg-secondary">
                          <q.icon className="size-4 text-muted-foreground" />
                          {q.label}
                          <ArrowRight className="ml-auto size-3.5 text-muted-foreground" />
                        </button>
                      ))}
                    </div>
                  )}
                  {results &&
                    groups.map((g) =>
                      results[g.key]?.length ? (
                        <div key={g.key} className="mb-1">
                          <p className="px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{g.label}</p>
                          {results[g.key].map((r) => (
                            <button key={r.id} onClick={() => go(`${g.base}/${r.id}`)} className="flex w-full items-center gap-3 rounded-lg px-2 py-2 text-sm hover:bg-secondary">
                              <g.icon className="size-4 text-muted-foreground" />
                              <span className="truncate">{r.label}</span>
                            </button>
                          ))}
                        </div>
                      ) : null,
                    )}
                  {query.trim() && results && groups.every((g) => !results[g.key]?.length) && (
                    <p className={cn("px-3 py-8 text-center text-sm text-muted-foreground")}>No results for “{query}”.</p>
                  )}
                </div>
              </motion.div>
            </div>
          )}
        </AnimatePresence>,
        document.body,
      )}
    </>
  );
}
