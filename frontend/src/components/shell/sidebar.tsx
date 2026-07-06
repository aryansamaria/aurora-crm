"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, Users, Building2, Target, KanbanSquare, CalendarClock,
  Package, FileText, Workflow, BarChart3, Settings, Sparkles, UserPlus,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV: { section: string; items: { href: string; label: string; icon: React.ElementType }[] }[] = [
  {
    section: "Sell",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/pipeline", label: "Pipeline", icon: KanbanSquare },
      { href: "/leads", label: "Leads", icon: UserPlus },
      { href: "/opportunities", label: "Opportunities", icon: Target },
    ],
  },
  {
    section: "Relationships",
    items: [
      { href: "/contacts", label: "Contacts", icon: Users },
      { href: "/companies", label: "Companies", icon: Building2 },
      { href: "/activities", label: "Activities", icon: CalendarClock },
    ],
  },
  {
    section: "Revenue",
    items: [
      { href: "/products", label: "Products", icon: Package },
      { href: "/quotes", label: "Quotes", icon: FileText },
    ],
  },
  {
    section: "Grow",
    items: [
      { href: "/automations", label: "Automations", icon: Workflow },
      { href: "/reports", label: "Reports", icon: BarChart3 },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-sidebar md:flex">
      <div className="flex h-14 items-center gap-2 px-5 text-[15px] font-semibold">
        <div className="flex size-7 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <Sparkles className="size-4" />
        </div>
        Aurora
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4 no-scrollbar">
        {NAV.map((group) => (
          <div key={group.section}>
            <p className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground/70">
              {group.section}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active = pathname === item.href || pathname.startsWith(item.href + "/");
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors",
                      active
                        ? "bg-primary/10 text-primary"
                        : "text-sidebar-foreground hover:bg-secondary hover:text-foreground",
                    )}
                  >
                    <item.icon className={cn("size-4", active ? "text-primary" : "text-muted-foreground")} />
                    {item.label}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
    </aside>
  );
}
