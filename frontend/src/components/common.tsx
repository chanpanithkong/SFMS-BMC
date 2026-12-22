"use client";

import { AlertOctagon, AlertTriangle, Inbox, Info, type LucideIcon, RefreshCw, Wifi, WifiOff } from "lucide-react";
import React, { useEffect, useRef } from "react";
import { useAuth } from "@/components/auth-provider";
import { Badge, Button, Card, Skeleton, type Tone, cn } from "@/components/ui";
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
      <div className="rounded-xl bg-danger-soft p-5 text-sm text-danger">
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

export function Empty({ text, icon: Icon = Inbox }: { text: string; icon?: LucideIcon }) {
  const { tr } = useAuth();
  return (
    <div className="flex flex-col items-center gap-3 p-8 text-center">
      <span aria-hidden className="grid size-14 place-items-center rounded-full bg-accent text-primary">
        <Icon className="size-6" />
      </span>
      <p className="max-w-sm text-sm text-muted-foreground">{tr(text)}</p>
    </div>
  );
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
    <div role="group" aria-label={tr(label)} className="inline-flex rounded-lg bg-foreground/[0.06] p-1">
      {options.map(([v, text]) => (
        <button
          key={v}
          type="button"
          aria-pressed={value === v}
          onClick={() => onChange(v)}
          className={cn(
            "min-h-9 rounded-md px-3 text-xs font-medium transition-colors",
            value === v ? "bg-card font-semibold text-primary shadow-sm" : "text-muted-foreground hover:text-foreground"
          )}
        >
          {tr(text)}
        </button>
      ))}
    </div>
  );
}

/** One measured value: the number, its judgement in words, and an optional picture of it. */
export function MetricTile({
  label,
  value,
  unit,
  sub,
  badge,
  children,
}: {
  label: string;
  value: string;
  unit?: string;
  sub?: string;
  badge?: { text: string; tone: Tone };
  children?: React.ReactNode;
}) {
  const { tr } = useAuth();
  return (
    <Card className="flex h-full flex-col p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-medium text-muted-foreground">{label}</p>
        {badge && <Badge tone={badge.tone}>{tr(badge.text)}</Badge>}
      </div>
      <p className="mt-1 flex items-baseline gap-1 text-3xl font-bold tabular-nums">
        <span>{value}</span>
        {unit && <span className="text-sm font-medium text-muted-foreground">{unit}</span>}
      </p>
      <div className="mt-auto space-y-2 pt-3">
        {children}
        {sub && <p className="text-xs text-muted-foreground">{sub}</p>}
      </div>
    </Card>
  );
}

/** A question before something that needs care. It opens from the bottom on a phone. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onClose={onClose}
      onClick={(e) => e.target === e.currentTarget && ref.current?.close()}
      className="rise mb-0 w-full max-w-none rounded-t-2xl bg-card p-0 text-card-foreground shadow-xl backdrop:bg-black/50 sm:mb-auto sm:max-w-md sm:rounded-2xl"
    >
      <div className="p-6">
        <h2 className="text-lg font-bold">{title}</h2>
        {children}
      </div>
    </dialog>
  );
}
