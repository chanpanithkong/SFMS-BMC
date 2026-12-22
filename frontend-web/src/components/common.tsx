"use client";

import { AlertTriangle, CheckCircle2, CircleHelp, CloudOff, Info, Loader2, OctagonAlert, Sprout, Wifi, WifiOff } from "lucide-react";
import React, { useEffect, useId, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { useLive } from "@/components/live";
import { Badge, Button, cn, Input, Modal } from "@/components/ui";
import { DAYS, HEALTH_STATUS, SEVERITIES } from "@/lib/labels";
import type { HealthItem, Severity } from "@/lib/types";

/** Shows loading and errors, then the content. */
export function Load<T>({ of, children }: { of: { data: T | null; error: unknown; reload: () => void }; children: (data: T) => React.ReactNode }) {
  const { tr, errorText } = useAuth();
  if (of.data !== null) return <>{children(of.data)}</>;
  if (of.error)
    return (
      <div role="alert" className="flex flex-col items-center gap-4 px-4 py-14 text-center text-sm">
        <span className="grid size-14 place-items-center rounded-full bg-danger-soft text-danger">
          <CloudOff className="size-6" />
        </span>
        <p className="max-w-md font-medium text-danger">{errorText(of.error)}</p>
        <Button variant="outline" size="lg" onClick={() => of.reload()}>
          {tr("Try again")}
        </Button>
      </div>
    );
  return (
    <div role="status" aria-label={tr("Loading")} className="grid animate-pulse gap-4 p-1 sm:grid-cols-2">
      {[0, 1, 2, 3].map((n) => (
        <div key={n} className="h-32 rounded-xl bg-foreground/[0.06]" />
      ))}
    </div>
  );
}

export function Empty({ text, icon: Icon = Sprout }: { text: string; icon?: React.ComponentType<{ className?: string }> }) {
  const { tr } = useAuth();
  return (
    <div className="flex flex-col items-center gap-3 px-4 py-12 text-center">
      <span aria-hidden className="grid size-14 place-items-center rounded-full bg-accent text-primary">
        <Icon className="size-6" />
      </span>
      <p className="max-w-sm text-sm text-muted-foreground">{tr(text)}</p>
    </div>
  );
}

/** Severity is shown by icon, text and colour, never by colour alone (IF-UI-03). */
export function SeverityBadge({ severity }: { severity: Severity }) {
  const { tr } = useAuth();
  const [tone, Icon] = ({ critical: ["rose", OctagonAlert], warning: ["amber", AlertTriangle], info: ["blue", Info] } as const)[severity];
  return (
    <Badge tone={tone}>
      <Icon className="size-3" />
      {tr(SEVERITIES[severity])}
    </Badge>
  );
}

export function HealthBadge({ status }: { status: HealthItem["status"] }) {
  const { tr } = useAuth();
  const [tone, Icon] = ({ ok: ["emerald", CheckCircle2], warning: ["amber", AlertTriangle], critical: ["rose", OctagonAlert], unknown: ["slate", CircleHelp] } as const)[status];
  return (
    <Badge tone={tone}>
      <Icon className="size-3" />
      {tr(HEALTH_STATUS[status])}
    </Badge>
  );
}

export function OnlineBadge({ online }: { online: boolean }) {
  const { tr } = useAuth();
  return (
    <Badge tone={online ? "emerald" : "rose"}>
      {online ? <Wifi className="size-3" /> : <WifiOff className="size-3" />}
      {online ? tr("Online") : tr("Offline")}
    </Badge>
  );
}

export function Field({ label, hint, error, children, className }: { label: string; hint?: string; error?: string; children: React.ReactElement; className?: string }) {
  const { tr } = useAuth();
  const id = useId();
  return (
    <div className={cn("grid content-start gap-1.5", className)}>
      <label id={`${id}-label`} htmlFor={id} className="text-sm font-medium">
        {tr(label)}
      </label>
      {React.cloneElement(children as React.ReactElement<{ id?: string; "aria-describedby"?: string }>, { id, "aria-describedby": hint || error ? `${id}-hint` : undefined })}
      {(hint || error) && (
        <p id={`${id}-hint`} className={cn("text-xs", error ? "text-danger" : "text-muted-foreground")}>
          {error ?? tr(hint ?? "")}
        </p>
      )}
    </div>
  );
}

export function Check({ label, checked, onChange, disabled }: { label: string; checked: boolean; onChange: (on: boolean) => void; disabled?: boolean }) {
  const { tr } = useAuth();
  return (
    <label className={cn("flex min-h-11 cursor-pointer items-center gap-3 text-sm", disabled && "cursor-not-allowed opacity-50")}>
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span>{tr(label)}</span>
    </label>
  );
}

/** Row of options where exactly one is chosen. */
export function Segmented<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (value: T) => void }) {
  const { tr } = useAuth();
  return (
    <div role="group" aria-label={tr(label)} className="inline-flex flex-wrap rounded-xl bg-foreground/[0.06] p-1">
      {options.map(([key, text]) => (
        <button
          key={key}
          type="button"
          aria-pressed={value === key}
          onClick={() => onChange(key)}
          className={cn(
            "min-h-10 cursor-pointer rounded-lg px-3.5 text-sm font-medium transition-colors",
            value === key ? "bg-card font-semibold text-primary shadow-sm" : "text-muted-foreground hover:text-foreground"
          )}
        >
          {tr(text)}
        </button>
      ))}
    </div>
  );
}

/** Run an action once, show its error, and report success. */
export function useAction() {
  const { errorText } = useAuth();
  const { notify } = useLive();
  const [busy, setBusy] = useState(false);
  const run = async (action: () => Promise<unknown>, success?: string): Promise<boolean> => {
    if (busy) return false;
    setBusy(true);
    try {
      await action();
      if (success) notify(success);
      return true;
    } catch (e) {
      notify(errorText(e), false);
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { busy, run };
}

export function FormButtons({ children }: { children: React.ReactNode }) {
  return <div className="mt-6 flex flex-wrap justify-end gap-2">{children}</div>;
}

export function Confirm({
  open,
  title,
  children,
  action,
  danger = false,
  busy,
  disabled,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  children: React.ReactNode;
  action: string;
  danger?: boolean;
  busy?: boolean;
  disabled?: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const { tr } = useAuth();
  const { connected } = useLive();
  return (
    <Modal open={open} onClose={onClose} title={title} maxWidth="max-w-md">
      <div className="space-y-4 text-sm">{children}</div>
      <FormButtons>
        <Button variant="outline" size="lg" onClick={onClose}>
          {tr("Cancel")}
        </Button>
        <Button variant={danger ? "danger" : "primary"} size="lg" disabled={busy || disabled || !connected} onClick={onConfirm}>
          {busy && <Loader2 className="size-4 animate-spin" />}
          {tr(action)}
        </Button>
      </FormButtons>
    </Modal>
  );
}

/** Seconds left of a timer that a node reported at `since`. */
export function useCountdown(seconds: number | null | undefined, since: string | undefined): number {
  const [, tick] = useState(0);
  const total = seconds ?? 0;
  const start = useRef({ key: "", at: 0 });
  const key = `${total}|${since}`;
  if (start.current.key !== key) {
    const age = since ? Date.now() - new Date(since).getTime() : 0;
    // A wrong clock in this browser must not change the result by more than the reporting interval
    start.current = { key, at: Date.now() - Math.min(Math.max(age, 0), 35000) };
  }
  useEffect(() => {
    if (total <= 0) return;
    const timer = window.setInterval(() => tick((n) => n + 1), 1000);
    return () => window.clearInterval(timer);
  }, [total, key]);
  return Math.max(0, Math.round(total - (Date.now() - start.current.at) / 1000));
}

/** Minutes with large quick choices, for a thumb on a phone. The number can also be typed. */
export function Minutes({ label, hint, min = 1, max, value, onChange }: { label: string; hint?: string; min?: number; max: number; value: string; onChange: (value: string) => void }) {
  const { tr } = useAuth();
  const quick = [...new Set([5, 10, 15, 30, 60, 120, 240, 720].filter((n) => n >= min && n <= max))].slice(0, 6);
  return (
    <div className="grid gap-3">
      <Field label={label} hint={hint}>
        <Input className="h-14 text-center text-2xl font-bold tabular-nums" type="number" inputMode="numeric" required min={min} max={max} value={value} onChange={(e) => onChange(e.target.value)} />
      </Field>
      <div role="group" aria-label={tr(label)} className={cn("grid grid-cols-3 gap-2", quick.length < 6 && "sm:flex")}>
        {quick.map((n) => (
          <button
            key={n}
            type="button"
            aria-pressed={Number(value) === n}
            onClick={() => onChange(String(n))}
            className={cn(
              "min-h-11 flex-1 cursor-pointer rounded-lg px-3 text-sm font-semibold whitespace-nowrap transition-colors",
              Number(value) === n ? "bg-primary text-primary-foreground" : "bg-accent text-accent-foreground hover:bg-primary/20"
            )}
          >
            {tr("{n} min", { n })}
          </button>
        ))}
      </div>
    </div>
  );
}

/** Days of the week as small chips. */
export function DayChips({ days }: { days: number[] }) {
  const { tr } = useAuth();
  return (
    <ul className="flex flex-wrap gap-1">
      {DAYS.map((name, i) => {
        const on = days.includes(i + 1);
        return (
          <li key={name} aria-hidden={!on} className={cn("rounded-md px-2 py-0.5 text-xs font-semibold", on ? "bg-accent text-accent-foreground" : "bg-muted/60 font-normal text-muted-foreground line-through")}>
            {tr(name)}
          </li>
        );
      })}
    </ul>
  );
}
