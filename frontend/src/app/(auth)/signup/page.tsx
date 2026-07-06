"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api, tokenStore, ApiError } from "@/lib/api";
import type { TokenPair } from "@/lib/types";

export default function SignupPage() {
  const router = useRouter();
  const [form, setForm] = React.useState({ full_name: "", email: "", password: "", organization_name: "" });
  const [loading, setLoading] = React.useState(false);

  function set<K extends keyof typeof form>(k: K, v: string) {
    setForm((f) => ({ ...f, [k]: v }));
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const tokens = await api.post<TokenPair>("/auth/signup", form, { auth: false });
      tokenStore.set(tokens.access_token, tokens.refresh_token);
      const session = await api.get<{ active_organization_id: string | null }>("/auth/session");
      if (session.active_organization_id) tokenStore.setOrg(session.active_organization_id);
      toast.success("Welcome to Aurora CRM!");
      router.push("/dashboard");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Signup failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Create your workspace</h2>
        <p className="mt-1 text-sm text-muted-foreground">Start closing more deals in minutes.</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="full_name">Full name</Label>
          <Input id="full_name" required value={form.full_name} onChange={(e) => set("full_name", e.target.value)} placeholder="Ada Lovelace" />
        </div>
        <div className="space-y-2">
          <Label htmlFor="org">Organization name</Label>
          <Input id="org" required value={form.organization_name} onChange={(e) => set("organization_name", e.target.value)} placeholder="Acme Inc" />
        </div>
        <div className="space-y-2">
          <Label htmlFor="email">Work email</Label>
          <Input id="email" type="email" required value={form.email} onChange={(e) => set("email", e.target.value)} placeholder="you@company.com" />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input id="password" type="password" required minLength={8} value={form.password} onChange={(e) => set("password", e.target.value)} placeholder="At least 8 characters" />
        </div>
        <Button type="submit" className="w-full" loading={loading}>Create account</Button>
      </form>
      <p className="text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-primary hover:underline">Sign in</Link>
      </p>
    </div>
  );
}
