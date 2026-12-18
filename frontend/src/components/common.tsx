"use client";

import { AlertOctagon, AlertTriangle, Info, RefreshCw, Wifi, WifiOff } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Badge, Button, Skeleton, cn } from "@/components/ui";
import { SEVERITIES } from "@/lib/labels";
import type { Severity } from "@/lib/types";

export function Load<T>({
  of: query,
  children,
}: {
  of: { data: T | null; error: unknown; reload: () => void };
  children: (data: T) => React.ReactNode;
}) {
  const { tr, errorText } = useAuth();
  if (query.error && !query.data) {
    return (
      <div className="rounded-xl border border-danger/30 bg-danger-soft p-5 text-sm text-danger">
        <p className="font-medium">{errorText(query.error)}</p>
        <Button variant="outline" size="sm" className="mt-3" onClick={() => void query.reload()}>
          <RefreshCw className="size-3.5" />
          {tr("Try again")}
        </Button>
      </div>
    );
  }
  if (!query.data) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-10 w-56" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Skeleton className="h-36" />
          <Skeleton className="h-36" />
          <Skeleton className="h-36" />
        </div>
      </div>
    );
  }
  return <>{children(query.data)}</>;
}

export function Empty({ text }: { text: string }) {
  const { tr } = useAuth();
  return <p className="p-6 text-center text-sm text-muted-foreground">{tr(text)}</p>;
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  const { tr } = useAuth();
  if (severity === "critical") {
    return (
      <Badge tone="red">
        <AlertOctagon className="size-3.5" aria-hidden />
        {tr(SEVERITIES.critical)}
      </Badge>
    );
  }
  if (severity === "warning") {
    return (
      <Badge tone="amber">
        <AlertTriangle className="size-3.5" aria-hidden />
        {tr(SEVERITIES.warning)}
      </Badge>
    );
  }
  return (
    <Badge tone="blue">
      <Info className="size-3.5" aria-hidden />
      {tr(SEVERITIES.info)}
    </Badge>
  );
}

export function OnlineBadge({ online }: { online: boolean }) {
  const { tr } = useAuth();
  return online ? (
    <Badge tone="emerald">
      <Wifi className="size-3.5" aria-hidden />
      {tr("Online")}
    </Badge>
  ) : (
    <Badge tone="red">
      <WifiOff className="size-3.5" aria-hidden />
      {tr("Offline")}
    </Badge>
  );
}

export function Segmented<T extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: T;
  onChange: (value: T) => void;
  options: readonly [T, string][];
}) {
  const { tr } = useAuth();
  return (
    <div role="group" aria-label={tr(label)} className="inline-flex rounded-lg border border-border bg-muted p-0.5">
      {options.map(([v, text]) => (
        <button
          key={v}
          type="button"
          aria-pressed={value === v}
          onClick={() => onChange(v)}
          className={cn(
            "min-h-9 rounded-md px-3 text-xs font-medium transition-colors",
            value === v ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
          )}
        >
          {tr(text)}
        </button>
      ))}
    </div>
  );
}

export function MetricTile({
  label,
  value,
  unit,
  sub,
  tone = "neutral",
}: {
  label: string;
  value: string;
  unit?: string;
  sub?: string;
  tone?: "neutral" | "ok" | "warn" | "bad";
}) {
  const border =
    tone === "bad"
      ? "border-danger/40 bg-danger-soft/40"
      : tone === "warn"
      ? "border-warning/40 bg-warning-soft/40"
      : tone === "ok"
      ? "border-success/30 bg-success-soft/30"
      : "border-border bg-card";
  return (
    <div className={cn("rounded-xl border p-4", border)}>
      <p className="text-xs font-medium text-muted-foreground">{label}</p>
      <p className="mt-1 flex items-baseline gap-1 text-2xl font-semibold tabular-nums">
        <span>{value}</span>
        {unit && <span className="text-sm font-normal text-muted-foreground">{unit}</span>}
      </p>
      {sub && <p className="mt-1 text-xs text-muted-foreground">{sub}</p>}
    </div>
  );
}
