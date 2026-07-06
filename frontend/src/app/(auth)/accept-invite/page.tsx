"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { api, tokenStore, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import type { TokenPair } from "@/lib/types";

function Accept() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [fullName, setFullName] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [loading, setLoading] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const tokens = await api.post<TokenPair>(
        "/auth/accept-invite",
        { token, full_name: fullName || undefined, password: password || undefined },
        { auth: false },
      );
      tokenStore.set(tokens.access_token, tokens.refresh_token);
      const s = await api.get<{ active_organization_id: string | null }>("/auth/session");
      if (s.active_organization_id) tokenStore.setOrg(s.active_organization_id);
      toast.success("You're in! Welcome aboard.");
      router.push("/dashboard");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not accept invitation");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Accept your invitation</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Set up your account to join the team. Leave blank if you already have an account.
        </p>
      </div>
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="name">Full name</Label>
          <Input id="name" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Ada Lovelace" />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input id="password" type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" />
        </div>
        <Button type="submit" className="w-full" loading={loading}>Join organization</Button>
      </form>
    </div>
  );
}

export default function AcceptInvitePage() {
  return (
    <React.Suspense fallback={null}>
      <Accept />
    </React.Suspense>
  );
}
