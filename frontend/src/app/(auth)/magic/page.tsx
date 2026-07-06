"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { api, tokenStore } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { XCircle, Loader2 } from "lucide-react";
import type { TokenPair } from "@/lib/types";

function Magic() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [error, setError] = React.useState(false);

  React.useEffect(() => {
    if (!token) return setError(true);
    api
      .post<TokenPair>("/auth/magic-link/verify", { token }, { auth: false })
      .then(async (tokens) => {
        tokenStore.set(tokens.access_token, tokens.refresh_token);
        const s = await api.get<{ active_organization_id: string | null }>("/auth/session");
        if (s.active_organization_id) tokenStore.setOrg(s.active_organization_id);
        router.push("/dashboard");
      })
      .catch(() => setError(true));
  }, [token, router]);

  if (error) {
    return (
      <div className="space-y-4 text-center">
        <XCircle className="mx-auto size-12 text-destructive" />
        <h2 className="text-2xl font-semibold">Link expired</h2>
        <p className="text-sm text-muted-foreground">This magic link is invalid or has expired.</p>
        <Link href="/login"><Button variant="outline" className="w-full">Back to login</Button></Link>
      </div>
    );
  }

  return (
    <div className="space-y-4 text-center">
      <Loader2 className="mx-auto size-10 animate-spin text-primary" />
      <p className="text-sm text-muted-foreground">Signing you in…</p>
    </div>
  );
}

export default function MagicPage() {
  return (
    <React.Suspense fallback={null}>
      <Magic />
    </React.Suspense>
  );
}
