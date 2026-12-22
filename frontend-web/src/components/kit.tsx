"use client";

import { Droplets, Egg, House, Leaf, Loader2, MoreHorizontal, Sprout } from "lucide-react";
import React, { useCallback, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { useDismissPopover } from "@/components/display-settings";
import { cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import type { ZoneType } from "@/lib/types";

type IconType = React.ComponentType<{ className?: string }>;

/** One icon and one colour for each kind of place, the same as in the phone app. */
export const PLACES: Record<ZoneType, { label: string; href: string; icon: IconType; tone: string; border: string; solid: string }> = {
  house: { label: msg("House"), href: "/house", icon: House, tone: "bg-house/[0.13] text-house", border: "border-house", solid: "bg-house" },
  poultry: { label: msg("Poultry"), href: "/poultry", icon: Egg, tone: "bg-poultry/[0.13] text-poultry", border: "border-poultry", solid: "bg-poultry" },
  hydroponic: { label: msg("Hydroponics"), href: "/hydroponics", icon: Sprout, tone: "bg-hydro/[0.13] text-hydro", border: "border-hydro", solid: "bg-hydro" },
  irrigation: { label: msg("Irrigation"), href: "/irrigation", icon: Droplets, tone: "bg-irrigation/[0.13] text-irrigation", border: "border-irrigation", solid: "bg-irrigation" },
};

/** An icon on a soft coloured square. */
export function Bubble({ icon: Icon, tone = "bg-accent text-primary", size = "md", className }: { icon: IconType; tone?: string; size?: "sm" | "md" | "lg"; className?: string }) {
  return (
    <span aria-hidden className={cn("grid shrink-0 place-items-center", { sm: "size-9 rounded-lg", md: "size-11 rounded-lg", lg: "size-14 rounded-xl" }[size], tone, className)}>
      <Icon className={{ sm: "size-4", md: "size-5", lg: "size-7" }[size]} />
    </span>
  );
}

/** The leaf of the brand. */
export function Logo({ className }: { className?: string }) {
  return (
    <span aria-hidden className={cn("grid size-10 shrink-0 place-items-center rounded-lg bg-white/[0.14] text-leaf ring-1 ring-white/20", className)}>
      <Leaf className="size-1/2 fill-current" />
    </span>
  );
}

/** The large coloured card on top of a page: how things are, in one look. */
export function Hero({
  eyebrow,
  title,
  status,
  stats,
  actions,
  children,
}: {
  eyebrow?: string;
  title: string;
  status: { icon: IconType; text: string; ok: boolean };
  stats: { label: string; value: React.ReactNode; href?: string }[];
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  const { tr } = useAuth();
  return (
    <section className="relative mb-6 overflow-hidden rounded-2xl bg-hero p-5 text-white shadow-card sm:p-7">
      <Leaf aria-hidden className="pointer-events-none absolute -top-10 -right-8 size-56 fill-white/[0.06] text-white/[0.09] sm:size-72" strokeWidth={0.75} />
      <div className="relative flex flex-wrap items-end justify-between gap-x-8 gap-y-6">
        <div className="min-w-0">
          {eyebrow && <p className="text-sm font-medium text-white/85">{eyebrow}</p>}
          <h1 className="mt-0.5 break-words text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
          <p className="mt-4 inline-flex items-center gap-2.5 rounded-xl bg-white/[0.14] px-4 py-2.5 text-sm font-semibold ring-1 ring-white/10">
            <status.icon className={cn("size-5 shrink-0", status.ok ? "text-white" : "text-leaf")} />
            {status.text}
          </p>
        </div>
        <ul className="grid w-full auto-cols-fr grid-flow-col gap-2 sm:w-auto sm:gap-3">
          {stats.map((s) => {
            const body = (
              <>
                <span className="block text-2xl font-bold tabular-nums sm:text-3xl">{s.value}</span>
                <span className="mt-0.5 block text-xs font-medium text-white/90 sm:text-sm">{tr(s.label)}</span>
              </>
            );
            const box = "block h-full rounded-xl bg-black/[0.16] px-3 py-3 sm:min-w-32 sm:px-4";
            return (
              <li key={s.label}>
                {s.href ? (
                  <Link href={s.href} className={cn(box, "transition-colors hover:bg-black/25 focus-visible:outline-white")}>
                    {body}
                  </Link>
                ) : (
                  <div className={box}>{body}</div>
                )}
              </li>
            );
          })}
        </ul>
      </div>
      {actions && <div className="relative mt-5 flex flex-wrap gap-2">{actions}</div>}
      {children && <div className="relative mt-5">{children}</div>}
    </section>
  );
}

/** Heading of a group of cards. */
export function GroupTitle({ icon, tone, title, count, action }: { icon: IconType; tone?: string; title: string; count?: number; action?: React.ReactNode }) {
  const { tr } = useAuth();
  return (
    <div className="mb-3 flex flex-wrap items-center gap-3">
      <Bubble icon={icon} tone={tone} size="sm" />
      <h2 className="text-lg font-bold tracking-tight">{tr(title)}</h2>
      {count !== undefined && <span className="rounded-full bg-foreground/[0.07] px-2.5 py-0.5 text-xs font-semibold text-muted-foreground tabular-nums">{count}</span>}
      {action && <div className="ml-auto">{action}</div>}
    </div>
  );
}

/** On or off, like a switch on the wall. It shows what the device reported, never a guess. */
export function Switch({ on, label, busy, disabled, onChange, tone = "bg-primary" }: { on: boolean; label: string; busy?: boolean; disabled?: boolean; onChange: () => void; tone?: string }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} aria-busy={busy} disabled={disabled} onClick={onChange} className="-m-1.5 grid min-h-11 cursor-pointer place-items-center rounded-full p-1.5 disabled:cursor-not-allowed disabled:opacity-50">
      <span className={cn("flex h-8 w-14 items-center rounded-full border-2 p-0.5 transition-colors", on ? `${tone} border-transparent` : "border-muted-foreground/50 bg-foreground/[0.06]")}>
        <span className={cn("grid size-6 place-items-center rounded-full shadow transition-transform", on ? "translate-x-6 bg-card" : "scale-[0.85] bg-muted-foreground")}>
          {busy && <Loader2 className={cn("size-4 animate-spin", on ? "text-foreground" : "text-card")} />}
        </span>
      </span>
    </button>
  );
}

/** Where a value is, with the good range marked. The value and its judgement are also in words next to it. */
export function RangeBar({ value, low, high, from, to, tone = "emerald" }: { value: number | null | undefined; low: number; high: number; from: number; to: number; tone?: string }) {
  const at = (v: number) => `${Math.max(0, Math.min(100, ((v - from) / (to - from)) * 100))}%`;
  const dot = { emerald: "bg-success", amber: "bg-warning", rose: "bg-danger" }[tone] ?? "bg-muted-foreground";
  return (
    <div aria-hidden className="relative h-1.5 rounded-full bg-foreground/[0.09]">
      <span className="absolute inset-y-0 rounded-full bg-success/40" style={{ left: at(low), right: `calc(100% - ${at(high)})` }} />
      {typeof value === "number" && <span className={cn("absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-card shadow transition-[left] duration-500", dot)} style={{ left: `clamp(0.45rem, ${at(value)}, calc(100% - 0.45rem))` }} />}
    </div>
  );
}

/** The water in a tank as a picture. The number stands next to it. */
export function Tank({ level, dim, className }: { level: number | null | undefined; dim?: boolean; className?: string }) {
  const height = Math.max(0, Math.min(100, level ?? 0));
  return (
    <div aria-hidden className={cn("relative h-28 w-24 shrink-0 overflow-hidden rounded-t-lg rounded-b-xl border-[3px] border-muted-foreground/25 bg-foreground/[0.04]", dim && "opacity-50 grayscale", className)}>
      {typeof level === "number" && (
        <div className="absolute inset-x-0 bottom-0 transition-[height] duration-700" style={{ height: `${height}%`, background: "linear-gradient(var(--water), var(--water-deep))" }}>
          <svg viewBox="0 0 200 8" preserveAspectRatio="none" className="wave absolute -top-1.5 left-0 h-2 w-[200%]" style={{ fill: "var(--water)" }}>
            <path d="M0 4 Q25 -1 50 4 T100 4 T150 4 T200 4 V8 H0Z" />
          </svg>
        </div>
      )}
      <div className="absolute inset-y-3 right-1.5 flex flex-col justify-between">
        {[0, 1, 2, 3].map((n) => (
          <span key={n} className="h-0.5 w-2 rounded bg-foreground/25" />
        ))}
      </div>
    </div>
  );
}

/** Actions that are used seldom, behind one button. */
export function MoreMenu({ name, items }: { name: string; items: { label: string; icon: IconType; danger?: boolean; disabled?: boolean; onClick: () => void }[] }) {
  const { tr } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useDismissPopover(open, useCallback(() => setOpen(false), []));
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-label={tr("More actions for {name}", { name })}
        onClick={() => setOpen(!open)}
        className="grid size-11 cursor-pointer place-items-center rounded-lg border border-input bg-card shadow-sm transition-colors hover:bg-accent"
      >
        <MoreHorizontal className="size-5" />
      </button>
      {open && (
        <div className="rise absolute right-0 z-20 mt-2 w-60 max-w-[80vw] rounded-xl border border-border bg-popover p-1.5 text-popover-foreground shadow-xl">
          {items.map((i) => (
            <button
              key={i.label}
              type="button"
              disabled={i.disabled}
              onClick={() => {
                setOpen(false);
                i.onClick();
              }}
              className={cn("flex min-h-11 w-full cursor-pointer items-center gap-3 rounded-lg px-3 text-left text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50", i.danger ? "text-danger hover:bg-danger-soft" : "hover:bg-accent")}
            >
              <i.icon className="size-4 shrink-0" />
              {tr(i.label)}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
