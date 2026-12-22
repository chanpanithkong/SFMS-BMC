"use client";

import {
  Activity,
  ArrowRight,
  BellRing,
  Cctv,
  CheckCircle2,
  Cpu,
  Database,
  Gauge,
  HardDrive,
  MapPinned,
  Radio,
  ScrollText,
  Server,
  ShieldAlert,
  SlidersHorizontal,
  Thermometer,
  Users,
  Wifi,
} from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { HealthBadge, Load, OnlineBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, PageHeader, Section, StatCard, cn } from "@/components/ui";
import { Link } from "@/i18n/routing";
import { HEALTH } from "@/lib/labels";
import type { Health, HealthItem, Node, Paged, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const BAR_TONE: Record<HealthItem["status"], string> = {
  ok: "bg-emerald-500",
  warning: "bg-amber-500",
  critical: "bg-rose-500",
  unknown: "bg-slate-400",
};

function metricPct(key: string, val: number | string | null): number {
  if (typeof val !== "number") return 0;
  if (key === "cpu_temp") return Math.min(100, Math.max(0, (val / 95) * 100));
  return Math.min(100, Math.max(0, val));
}

function metricLabel(key: string, val: number | string | null): string {
  if (typeof val !== "number") return "–";
  if (key === "cpu_temp") return `${val.toFixed(1)} °C`;
  return `${val.toFixed(0)}%`;
}

export default function OverviewPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const devices = useApi<{ items: Node[] }>("/admin/devices", ["device."]);
  const zones = useApi<Zone[]>("/admin/zones", ["zone."]);
  const critical = useApi<Paged<unknown>>("/alerts?severity=critical&page_size=1", ["alert."]);
  const warning = useApi<Paged<unknown>>("/alerts?severity=warning&page_size=1", ["alert."]);
  const health = useApi<Health>("/admin/system/health", undefined, 30000);

  const nodes = (devices.data?.items ?? []).filter((n) => n.is_enabled);
  const online = nodes.filter((n) => n.online).length;
  const onlinePct = nodes.length ? Math.round((online / nodes.length) * 100) : 100;
  const hostEntries = health.data ? Object.entries(health.data.host) : [];
  const serviceEntries = health.data ? Object.entries(health.data.services) : [];
  const allHealth = [...hostEntries, ...serviceEntries];
  const bad = allHealth.filter(([, i]) => i.status === "warning" || i.status === "critical").length + (health.data?.backup.status === "critical" ? 1 : 0);
  const totalAlerts = critical.data && warning.data ? critical.data.total + warning.data.total : null;
  const hasCritical = (critical.data?.total ?? 0) > 0;
  const healthy = !hasCritical && bad === 0 && online === nodes.length;

  const shortcuts = [
    { href: "/admin/devices", label: "Devices", icon: Cpu },
    { href: "/admin/zones", label: "Zones", icon: MapPinned },
    { href: "/admin/cameras", label: "Cameras", icon: Cctv },
    { href: "/admin/alert-rules", label: "Alert rules", icon: SlidersHorizontal },
    { href: "/admin/users", label: "Users", icon: Users },
    { href: "/admin/audit-log", label: "Audit log", icon: ScrollText },
  ] as const;

  return (
    <>
      <PageHeader title="Overview" subtitle="Devices, alerts and the server at a glance." icon={Gauge} />

      {/* Live Status Hero Banner */}
      <div
        className={cn(
          "relative mb-6 overflow-hidden rounded-2xl border p-5 shadow-sm transition-colors",
          hasCritical
            ? "border-rose-500/30 bg-gradient-to-br from-rose-500/10 via-card to-card"
            : bad > 0 || online < nodes.length
              ? "border-amber-500/30 bg-gradient-to-br from-amber-500/10 via-card to-card"
              : "border-primary/25 bg-gradient-to-br from-primary/10 via-emerald-500/5 to-card"
        )}
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div
              className={cn(
                "flex size-11 shrink-0 items-center justify-center rounded-xl border",
                hasCritical
                  ? "border-rose-500/30 bg-rose-500/15 text-rose-600 dark:text-rose-400"
                  : bad > 0 || online < nodes.length
                    ? "border-amber-500/30 bg-amber-500/15 text-amber-600 dark:text-amber-400"
                    : "border-primary/30 bg-primary/15 text-primary"
              )}
            >
              {healthy ? <CheckCircle2 className="size-6" /> : <ShieldAlert className="size-6" />}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-semibold">
                  {hasCritical
                    ? tr("Critical alerts need attention")
                    : bad > 0 || online < nodes.length
                      ? tr("Some items need attention")
                      : tr("All systems running smoothly")}
                </h2>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-background/80 px-2.5 py-0.5 text-xs font-medium text-muted-foreground">
                  <span className={cn("size-2 rounded-full", healthy ? "bg-emerald-500 animate-pulse" : hasCritical ? "bg-rose-500 animate-pulse" : "bg-amber-500")} />
                  {tr("Live")}
                </span>
              </div>
              <p className="mt-0.5 text-sm text-muted-foreground">
                {tr("Online: {online}/{total} devices · Active alerts: {alerts}", {
                  online,
                  total: nodes.length,
                  alerts: totalAlerts ?? 0,
                })}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/admin/system"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border bg-background/80 px-3 text-sm font-medium transition-colors hover:border-primary/40 hover:text-primary"
            >
              <Activity className="size-4" />
              {tr("System health")}
            </Link>
            <Link
              href="/alerts"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-sm font-medium text-primary-foreground shadow-sm transition-opacity hover:opacity-90"
            >
              <BellRing className="size-4" />
              {tr("Alerts")}
            </Link>
          </div>
        </div>

        {/* Fleet availability bar */}
        {nodes.length > 0 && (
          <div className="mt-4">
            <div className="mb-1 flex items-center justify-between text-xs text-muted-foreground">
              <span>{tr("Device availability")}</span>
              <span className="font-mono font-medium text-foreground">{onlinePct}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
              <div
                className={cn("h-full rounded-full transition-all duration-500", onlinePct === 100 ? "bg-emerald-500" : onlinePct >= 75 ? "bg-amber-500" : "bg-rose-500")}
                style={{ width: `${onlinePct}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* 4 KPI Cards */}
      <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Devices online"
          value={devices.data ? `${online} / ${nodes.length}` : "–"}
          subvalue={nodes.length ? `${onlinePct}%` : undefined}
          icon={<Cpu className="size-4" />}
          accent={online < nodes.length ? "danger" : "success"}
        />
        <StatCard
          label="Active alerts"
          value={totalAlerts !== null ? totalAlerts : "–"}
          subvalue={tr("Critical: {critical}, warning: {warning}", { critical: critical.data?.total ?? 0, warning: warning.data?.total ?? 0 })}
          icon={<BellRing className="size-4" />}
          accent={critical.data?.total ? "danger" : warning.data?.total ? "warning" : "success"}
        />
        <StatCard
          label="Zones"
          value={zones.data ? zones.data.length : "–"}
          icon={<MapPinned className="size-4" />}
          accent="info"
        />
        <StatCard
          label="Server items that need attention"
          value={health.data ? bad : "–"}
          icon={<HardDrive className="size-4" />}
          accent={bad ? "warning" : "success"}
        />
      </div>

      {/* Main 2-Column Telemetry Grid */}
      <div className="mb-6 grid items-start gap-5 lg:grid-cols-2">
        {/* Devices Fleet */}
        <Section
          title="Devices"
          actions={
            <Link href="/admin/devices" className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
              {tr("Manage")}
              <ArrowRight className="size-3.5" />
            </Link>
          }
        >
          <Load of={devices}>
            {() => (
              <div className="grid gap-2.5">
                {nodes.map((n) => (
                  <div
                    key={n.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border/80 bg-muted/25 px-3.5 py-2.5 transition-colors hover:border-primary/30 hover:bg-muted/40"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className={cn("size-2 shrink-0 rounded-full", n.online ? "bg-emerald-500" : "bg-rose-500")} />
                        <span className="truncate font-medium">{pick(n)}</span>
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        {n.device_uid && <span className="font-mono">{n.device_uid}</span>}
                        {typeof n.heartbeat?.rssi === "number" && (
                          <span className="inline-flex items-center gap-1">
                            <Wifi className="size-3" />
                            {`${n.heartbeat.rssi} dBm`}
                          </span>
                        )}
                        {n.heartbeat?.firmware && <span className="font-mono">{`v${n.heartbeat.firmware}`}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <span>{format.seconds(n.last_seen_at)}</span>
                      <OnlineBadge online={n.online} />
                    </div>
                  </div>
                ))}
                {!nodes.length && <p className="py-6 text-center text-sm text-muted-foreground">{tr("No devices yet.")}</p>}
              </div>
            )}
          </Load>
        </Section>

        {/* Server Resources & Services */}
        <Section
          title="Server"
          actions={
            <Link href="/admin/system" className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
              {tr("Details")}
              <ArrowRight className="size-3.5" />
            </Link>
          }
        >
          <Load of={health}>
            {(h) => (
              <div className="space-y-4">
                {/* Host Resource Bars */}
                <div className="grid gap-3 sm:grid-cols-2">
                  {hostEntries.map(([k, item]) => (
                    <div key={k} className="rounded-xl border border-border/80 bg-muted/25 p-3">
                      <div className="mb-1.5 flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-1.5 font-medium text-muted-foreground">
                          {k === "cpu_temp" ? <Thermometer className="size-3.5" /> : <Server className="size-3.5" />}
                          {tr(HEALTH[k])}
                        </span>
                        <span className="font-mono font-semibold">{metricLabel(k, item.value)}</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                        <div className={cn("h-full rounded-full transition-all duration-500", BAR_TONE[item.status])} style={{ width: `${metricPct(k, item.value)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>

                {/* Service Status Tiles */}
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {serviceEntries.map(([k, item]) => (
                    <div key={k} className="flex items-center justify-between gap-2 rounded-lg border border-border/70 bg-background/60 px-2.5 py-2 text-xs">
                      <span className="inline-flex items-center gap-1.5 truncate font-medium">
                        {k === "mqtt" ? <Radio className="size-3.5 text-muted-foreground" /> : <Database className="size-3.5 text-muted-foreground" />}
                        <span className="truncate">{tr(HEALTH[k])}</span>
                      </span>
                      <HealthBadge status={item.status} />
                    </div>
                  ))}
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-border/70 bg-background/60 px-2.5 py-2 text-xs">
                    <span className="truncate font-medium">{tr("Last backup")}</span>
                    {h.backup.finished_at ? <HealthBadge status={h.backup.status} /> : <Badge tone="rose">{tr("No backup found")}</Badge>}
                  </div>
                </div>
              </div>
            )}
          </Load>
        </Section>
      </div>

      {/* Quick Admin Actions */}
      <Section title="Quick actions">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
          {shortcuts.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              className="group flex flex-col items-start gap-2 rounded-xl border border-border/80 bg-muted/20 p-3.5 text-sm font-medium transition-all hover:-translate-y-0.5 hover:border-primary/40 hover:bg-primary/5 hover:text-primary"
            >
              <div className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                <Icon className="size-4" />
              </div>
              <span>{tr(label)}</span>
            </Link>
          ))}
        </div>
      </Section>
    </>
  );
}
