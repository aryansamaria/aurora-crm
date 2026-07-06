"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api, tokenStore, ApiError } from "@/lib/api";
import type { TokenPair, MfaChallenge } from "@/lib/types";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [mfaToken, setMfaToken] = React.useState<string | null>(null);
  const [code, setCode] = React.useState("");

  async function finish(tokens: TokenPair) {
    tokenStore.set(tokens.access_token, tokens.refresh_token);
    const session = await api.get<{ active_organization_id: string | null }>("/auth/session");
    if (session.active_organization_id) tokenStore.setOrg(session.active_organization_id);
    router.push("/dashboard");
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.post<TokenPair | MfaChallenge>("/auth/login", { email, password });
      if ("mfa_required" in res) {
        setMfaToken(res.mfa_token);
        toast.info("Enter your two-factor code to continue.");
      } else {
        await finish(res);
      }
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  async function onVerifyMfa(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const tokens = await api.post<TokenPair>("/auth/login/mfa", { mfa_token: mfaToken, code });
      await finish(tokens);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid code");
    } finally {
      setLoading(false);
    }
  }

  async function magicLink() {
    if (!email) return toast.error("Enter your email first");
    try {
      await api.post("/auth/magic-link", { email });
      toast.success("Check your inbox for a sign-in link.");
    } catch {
      toast.error("Could not send magic link");
    }
  }

  if (mfaToken) {
    return (
      <div className="space-y-6">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">Two-factor authentication</h2>
          <p className="mt-1 text-sm text-muted-foreground">Enter the 6-digit code from your authenticator app.</p>
        </div>
        <form onSubmit={onVerifyMfa} className="space-y-4">
          <Input
            autoFocus
            inputMode="numeric"
            maxLength={6}
            placeholder="000000"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            className="text-center text-2xl tracking-[0.5em]"
          />
          <Button type="submit" className="w-full" loading={loading}>Verify</Button>
          <Button type="button" variant="ghost" className="w-full" onClick={() => setMfaToken(null)}>
            Back to login
          </Button>
        </form>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Welcome back</h2>
        <p className="mt-1 text-sm text-muted-foreground">Sign in to your Aurora CRM workspace.</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <Label htmlFor="password">Password</Label>
            <Link href="/forgot-password" className="text-xs text-primary hover:underline">Forgot?</Link>
          </div>
          <Input id="password" type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
        </div>
        <Button type="submit" className="w-full" loading={loading}>Sign in</Button>
      </form>
      <div className="relative">
        <div className="absolute inset-0 flex items-center"><span className="w-full border-t border-border" /></div>
        <div className="relative flex justify-center text-xs"><span className="bg-background px-2 text-muted-foreground">or</span></div>
      </div>
      <Button variant="outline" className="w-full" onClick={magicLink}>Email me a magic link</Button>
      <p className="text-center text-sm text-muted-foreground">
        New here?{" "}
        <Link href="/signup" className="font-medium text-primary hover:underline">Create an account</Link>
      </p>
    </div>
  );
}
