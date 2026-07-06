"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Moon, Sun, LogOut, Check, ChevronsUpDown, Building2, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn, relativeTime } from "@/lib/utils";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Dropdown, DropdownItem, DropdownLabel, DropdownSeparator } from "@/components/ui/dropdown";
import { CommandPalette } from "./command-palette";
import type { Notification, Page } from "@/lib/types";

function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);
  React.useEffect(() => setMounted(true), []);
  return (
    <Button variant="ghost" size="icon" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label="Toggle theme">
      {mounted && theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
    </Button>
  );
}

function Notifications() {
  const qc = useQueryClient();
  const { data } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<Page<Notification>>("/notifications", { page_size: 10 }),
    refetchInterval: 30_000,
  });
  const { data: count } = useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: () => api.get<{ unread: number }>("/notifications/unread-count"),
    refetchInterval: 30_000,
  });

  async function markAll() {
    await api.post("/notifications/read-all");
    qc.invalidateQueries({ queryKey: ["notifications"] });
  }

  const unread = count?.unread ?? 0;
  return (
    <Dropdown
      trigger={
        <Button variant="ghost" size="icon" className="relative">
          <Bell className="size-4" />
          {unread > 0 && (
            <span className="absolute right-1.5 top-1.5 flex size-4 items-center justify-center rounded-full bg-destructive text-[9px] font-bold text-destructive-foreground">
              {unread > 9 ? "9+" : unread}
            </span>
          )}
        </Button>
      }
      className="w-80"
    >
      <div className="flex items-center justify-between px-2 py-1.5">
        <span className="text-sm font-semibold">Notifications</span>
        {unread > 0 && (
          <button onClick={markAll} className="text-xs text-primary hover:underline">Mark all read</button>
        )}
      </div>
      <DropdownSeparator />
      <div className="max-h-80 overflow-y-auto">
        {data?.items.length ? (
          data.items.map((n) => (
            <div key={n.id} className={cn("flex flex-col gap-0.5 rounded-md px-2 py-2", !n.is_read && "bg-primary/5")}>
              <span className="text-sm font-medium">{n.title}</span>
              {n.body && <span className="text-xs text-muted-foreground">{n.body}</span>}
              <span className="text-[11px] text-muted-foreground/70">{relativeTime(n.created_at)}</span>
            </div>
          ))
        ) : (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">You&apos;re all caught up.</p>
        )}
      </div>
    </Dropdown>
  );
}

function OrgSwitcher() {
  const { session, activeOrgId, switchOrg } = useAuth();
  const router = useRouter();
  const active = session?.organizations.find((o) => o.id === activeOrgId) ?? session?.organizations[0];
  if (!session) return null;
  return (
    <Dropdown
      align="start"
      trigger={
        <button className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm font-medium hover:bg-secondary">
          <div className="flex size-6 items-center justify-center rounded bg-primary/10 text-primary">
            <Building2 className="size-3.5" />
          </div>
          <span className="max-w-[140px] truncate">{active?.name ?? "Workspace"}</span>
          <ChevronsUpDown className="size-3.5 text-muted-foreground" />
        </button>
      }
      className="w-64"
    >
      <DropdownLabel>Workspaces</DropdownLabel>
      {session.organizations.map((o) => (
        <DropdownItem key={o.id} onClick={() => switchOrg(o.id)}>
          <Building2 />
          <span className="flex-1 truncate">{o.name}</span>
          {o.id === active?.id && <Check className="size-4 text-primary" />}
        </DropdownItem>
      ))}
      <DropdownSeparator />
      <DropdownItem onClick={() => router.push("/settings/organization?new=1")}>
        <Plus /> New workspace
      </DropdownItem>
    </Dropdown>
  );
}

export function Topbar() {
  const { session, logout } = useAuth();
  const router = useRouter();
  return (
    <header className="sticky top-0 z-40 flex h-14 items-center gap-3 border-b border-border glass px-4">
      <OrgSwitcher />
      <div className="mx-auto flex-1 max-w-xl px-4">
        <CommandPalette />
      </div>
      <div className="flex items-center gap-1">
        <ThemeToggle />
        <Notifications />
        <Dropdown
          trigger={
            <button className="ml-1 rounded-full outline-none ring-ring focus-visible:ring-2">
              <Avatar name={session?.user.full_name ?? "?"} src={session?.user.avatar_url} size="sm" />
            </button>
          }
        >
          <div className="px-2 py-1.5">
            <p className="text-sm font-medium">{session?.user.full_name}</p>
            <p className="truncate text-xs text-muted-foreground">{session?.user.email}</p>
          </div>
          <DropdownSeparator />
          <DropdownItem onClick={() => router.push("/settings/profile")}>Profile & security</DropdownItem>
          <DropdownItem onClick={() => router.push("/settings")}>Settings</DropdownItem>
          <DropdownSeparator />
          <DropdownItem destructive onClick={logout}>
            <LogOut /> Sign out
          </DropdownItem>
        </Dropdown>
      </div>
    </header>
  );
}
