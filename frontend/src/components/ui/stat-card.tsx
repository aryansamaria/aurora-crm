import { cn } from "@/lib/utils";
import { Card } from "./card";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string;
  icon?: React.ElementType;
  trend?: number;
  hint?: string;
  className?: string;
}

export function StatCard({ label, value, icon: Icon, trend, hint, className }: StatCardProps) {
  return (
    <Card className={cn("p-5", className)}>
      <div className="flex items-start justify-between">
        <p className="text-sm font-medium text-muted-foreground">{label}</p>
        {Icon && (
          <div className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <Icon className="size-4" />
          </div>
        )}
      </div>
      <p className="mt-2 text-2xl font-semibold tracking-tight">{value}</p>
      {(trend !== undefined || hint) && (
        <div className="mt-1 flex items-center gap-1 text-xs">
          {trend !== undefined && (
            <span className={cn("flex items-center gap-0.5 font-medium", trend >= 0 ? "text-success" : "text-destructive")}>
              {trend >= 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
              {Math.abs(trend)}%
            </span>
          )}
          {hint && <span className="text-muted-foreground">{hint}</span>}
        </div>
      )}
    </Card>
  );
}
