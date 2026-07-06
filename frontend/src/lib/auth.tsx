"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, tokenStore } from "./api";
import type { SessionResponse, TokenPair } from "./types";

interface AuthContextValue {
  session: SessionResponse | null;
  loading: boolean;
  permissions: Set<string>;
  hasPermission: (perm: string) => boolean;
  activeOrgId: string | null;
  refetch: () => void;
  logout: () => Promise<void>;
  switchOrg: (orgId: string) => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [ready, setReady] = React.useState(false);

  React.useEffect(() => setReady(true), []);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["session"],
    queryFn: () => api.get<SessionResponse>("/auth/session"),
    enabled: ready && !!tokenStore.access,
    retry: false,
  });

  const permissions = React.useMemo(
    () => new Set(data?.permissions ?? []),
    [data?.permissions],
  );

  const logout = React.useCallback(async () => {
    const refresh = tokenStore.refresh;
    try {
      if (refresh) await api.post("/auth/logout", { refresh_token: refresh });
    } catch {
      /* ignore */
    }
    tokenStore.clear();
    queryClient.clear();
    router.push("/login");
  }, [queryClient, router]);

  const switchOrg = React.useCallback(
    async (orgId: string) => {
      const tokens = await api.post<TokenPair>(`/organizations/${orgId}/switch`);
      tokenStore.set(tokens.access_token, tokens.refresh_token);
      tokenStore.setOrg(orgId);
      await queryClient.invalidateQueries();
      router.refresh();
    },
    [queryClient, router],
  );

  const value: AuthContextValue = {
    session: data ?? null,
    loading: !ready || isLoading,
    permissions,
    hasPermission: (perm) => permissions.has(perm),
    activeOrgId: data?.active_organization_id ?? tokenStore.org ?? null,
    refetch,
    logout,
    switchOrg,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = React.useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
