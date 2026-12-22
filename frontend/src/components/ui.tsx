"use client";

import { clsx, type ClassValue } from "clsx";
import { ChevronLeft, ChevronRight, type LucideIcon } from "lucide-react";
import React from "react";
import { twMerge } from "tailwind-merge";
import { useAuth } from "@/components/auth-provider";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

export type Tone = "neutral" | "emerald" | "amber" | "red" | "blue";

const TONE_CLASSES: Record<Tone, string> = {
  neutral: "border-border bg-secondary text-secondary-foreground",
  emerald: "border-success/30 bg-success-soft text-success",
  amber: "border-warning/30 bg-warning-soft text-warning",
  red: "border-danger/30 bg-danger-soft text-danger",
  blue: "border-info/30 bg-info-soft text-info",
};

export function Badge({
  tone = "neutral",
  className,
  children,
}: {
  tone?: Tone;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        TONE_CLASSES[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

const BTN_VARIANTS = {
  primary: "bg-primary text-primary-foreground shadow-sm hover:bg-primary/90",
  soft: "bg-accent text-accent-foreground hover:bg-primary/20",
  outline: "border border-input bg-card text-foreground shadow-sm hover:border-primary/40 hover:bg-accent",
  ghost: "text-foreground hover:bg-muted",
  danger: "bg-destructive text-white shadow-sm hover:bg-destructive/90",
};

const BTN_SIZES = {
  sm: "min-h-9 px-3 text-xs",
  md: "min-h-11 px-4 text-sm",
  lg: "min-h-11 px-5 text-sm font-medium",
};

export function Button({
  variant = "primary",
  size = "md",
  className,
  type = "button",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof BTN_VARIANTS;
  size?: keyof typeof BTN_SIZES;
}) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium whitespace-nowrap transition-colors [&>svg]:shrink-0 disabled:pointer-events-none disabled:opacity-50",
        BTN_VARIANTS[variant],
        BTN_SIZES[size],
        className
      )}
      {...props}
    />
  );
}

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "min-h-11 w-full rounded-lg border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm placeholder:text-muted-foreground focus-visible:border-ring focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/25 disabled:opacity-60",
        className
      )}
      {...props}
    />
  );
}

export function Select({ className, children, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "min-h-11 rounded-lg border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm focus-visible:border-ring focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/25 disabled:opacity-60",
        className
      )}
      {...props}
    >
      {children}
    </select>
  );
}

export function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return <div className={cn("overflow-hidden rounded-xl border border-border/70 bg-card text-card-foreground shadow-card", className)}>{children}</div>;
}

export function Section({
  title,
  description,
  icon: Icon,
  actions,
  flush,
  className,
  children,
}: {
  title: string;
  description?: string;
  icon?: LucideIcon;
  actions?: React.ReactNode;
  flush?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  const { tr } = useAuth();
  return (
    <section className={cn("overflow-hidden rounded-xl border border-border/70 bg-card text-card-foreground shadow-card", className)}>
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 pt-5 pb-3 sm:px-5">
        <div className="flex min-w-0 items-center gap-3">
          {Icon && (
            <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-primary">
              <Icon className="size-5" />
            </span>
          )}
          <div className="min-w-0">
            <h2 className="text-base font-bold tracking-tight">{tr(title)}</h2>
            {description && <p className="text-xs text-muted-foreground">{tr(description)}</p>}
          </div>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className={flush ? "border-t border-border/70" : "px-4 pb-5 sm:px-5"}>{children}</div>
    </section>
  );
}

export function PageHeader({
  title,
  subtitle,
  icon: Icon,
  tone = "bg-accent text-primary",
  action,
}: {
  title: string;
  subtitle?: string;
  icon?: LucideIcon;
  tone?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div className="flex min-w-0 items-center gap-3.5">
        {Icon && (
          <div className={cn("grid size-12 shrink-0 place-items-center rounded-xl", tone)}>
            <Icon className="size-6" aria-hidden />
          </div>
        )}
        <div>
          <h1 className="break-words text-2xl font-bold tracking-tight">{title}</h1>
          {subtitle && <p className="mt-0.5 text-sm text-muted-foreground">{subtitle}</p>}
        </div>
      </div>
      {action && <div className="flex flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-muted", className)} aria-hidden />;
}

export function PaginationBar({
  page,
  total,
  pageSize,
  onPage,
}: {
  page: number;
  total: number;
  pageSize: number;
  onPage: (next: number) => void;
}) {
  const { tr } = useAuth();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="flex items-center justify-between border-t border-border px-4 py-3 text-sm">
      <span className="text-muted-foreground tabular-nums">
        {tr("Page {page} of {pages}", { page, pages })}
      </span>
      <div className="flex items-center gap-2">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label={tr("Previous")}>
          <ChevronLeft className="size-4" />
          {tr("Previous")}
        </Button>
        <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label={tr("Next")}>
          {tr("Next")}
          <ChevronRight className="size-4" />
        </Button>
      </div>
    </div>
  );
}
