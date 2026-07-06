"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { Role } from "@/lib/types";

export default function RolesPage() {
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api.get<Role[]>("/roles") });

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {roles.isLoading
        ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-40 rounded-xl" />)
        : roles.data?.map((role) => (
            <Card key={role.id}>
              <CardHeader className="flex-row items-center justify-between space-y-0">
                <CardTitle className="capitalize">{role.name}</CardTitle>
                {role.is_system && <Badge variant="secondary">System</Badge>}
              </CardHeader>
              <CardContent>
                <p className="mb-3 text-sm text-muted-foreground">{role.description}</p>
                <div className="flex flex-wrap gap-1.5">
                  {role.permissions.length ? (
                    role.permissions.slice(0, 12).map((p) => <Badge key={p} variant="muted" className="font-mono text-[10px]">{p}</Badge>)
                  ) : (
                    <span className="text-xs text-muted-foreground">No permissions</span>
                  )}
                  {role.permissions.length > 12 && <Badge variant="muted" className="text-[10px]">+{role.permissions.length - 12} more</Badge>}
                </div>
              </CardContent>
            </Card>
          ))}
    </div>
  );
}
