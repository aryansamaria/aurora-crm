"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { CheckCircle2, XCircle, Loader2 } from "lucide-react";

function Verify() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [state, setState] = React.useState<"loading" | "ok" | "error">("loading");

  React.useEffect(() => {
    if (!token) return setState("error");
    api
      .post("/auth/verify-email", { token }, { auth: false })
      .then(() => setState("ok"))
      .catch(() => setState("error"));
  }, [token]);

  return (
    <div className="space-y-4 text-center">
      {state === "loading" && <Loader2 className="mx-auto size-10 animate-spin text-primary" />}
      {state === "ok" && (
        <>
          <CheckCircle2 className="mx-auto size-12 text-success" />
          <h2 className="text-2xl font-semibold">Email verified</h2>
          <p className="text-sm text-muted-foreground">Your email address is now confirmed.</p>
          <Link href="/dashboard"><Button className="w-full">Continue to dashboard</Button></Link>
        </>
      )}
      {state === "error" && (
        <>
          <XCircle className="mx-auto size-12 text-destructive" />
          <h2 className="text-2xl font-semibold">Verification failed</h2>
          <p className="text-sm text-muted-foreground">This link is invalid or has expired.</p>
          <Link href="/login"><Button variant="outline" className="w-full">Back to login</Button></Link>
        </>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <React.Suspense fallback={null}>
      <Verify />
    </React.Suspense>
  );
}
