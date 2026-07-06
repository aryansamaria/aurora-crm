import Link from "next/link";
import { Sparkles, TrendingUp, Zap, ShieldCheck } from "lucide-react";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen">
      {/* Brand panel */}
      <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-primary p-12 text-primary-foreground lg:flex">
        <div
          className="absolute inset-0 opacity-30"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 20%, rgba(255,255,255,.25), transparent 40%), radial-gradient(circle at 80% 60%, rgba(255,255,255,.15), transparent 45%)",
          }}
        />
        <Link href="/" className="relative flex items-center gap-2 text-xl font-semibold">
          <div className="flex size-9 items-center justify-center rounded-lg bg-white/20">
            <Sparkles className="size-5" />
          </div>
          Aurora CRM
        </Link>

        <div className="relative space-y-8">
          <h1 className="max-w-md text-4xl font-bold leading-tight tracking-tight">
            The CRM that moves as fast as your team.
          </h1>
          <div className="space-y-5">
            {[
              { icon: TrendingUp, title: "Pipeline that predicts", desc: "Weighted forecasts and win-rate insights in real time." },
              { icon: Zap, title: "Automation on autopilot", desc: "Trigger-condition-action workflows that never sleep." },
              { icon: ShieldCheck, title: "Enterprise-grade security", desc: "RBAC, 2FA, audit logs, and multi-tenant isolation." },
            ].map((f) => (
              <div key={f.title} className="flex gap-3">
                <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-white/15">
                  <f.icon className="size-5" />
                </div>
                <div>
                  <p className="font-medium">{f.title}</p>
                  <p className="text-sm text-primary-foreground/70">{f.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-sm text-primary-foreground/60">
          © {new Date().getFullYear()} Aurora CRM. Built for high-performing teams.
        </p>
      </div>

      {/* Form panel */}
      <div className="flex w-full flex-col items-center justify-center px-6 py-12 lg:w-1/2">
        <div className="w-full max-w-sm animate-slide-up">{children}</div>
      </div>
    </div>
  );
}
