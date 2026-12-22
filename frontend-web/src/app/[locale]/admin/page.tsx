"use client";

import {
  ArrowRight,
  BellRing,
  Cctv,
  CheckCircle2,
  Cpu,
  Database,
  LoaderCircle,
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
import { Hero } from "@/components/kit";
import { useApi } from "@/components/live";
import { Badge, Section, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { HEALTH } from "@/lib/labels";
import type { Health, HealthItem, Node, Paged, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const BAR_TONE: Record<HealthItem["status"], string> = {
  ok: "bg-success",
  warning: "bg-warning",
  critical: "bg-danger",
  unknown: "bg-muted-foreground",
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
  const hostEntries = health.data ? Object.entries(health.data.host) : [];
  const serviceEntries = health.data ? Object.entries(health.data.services) : [];
  const allHealth = [...hostEntries, ...serviceEntries];
  const bad = allHealth.filter(([, i]) => i.status === "warning" || i.status === "critical").length + (health.data?.backup.status === "critical" ? 1 : 0);
  const totalAlerts = critical.data && warning.data ? critical.data.total + warning.data.total : null;
  const hasCritical = (critical.data?.total ?? 0) > 0;
  const loaded = !!devices.data && !!health.data && totalAlerts !== null; // never "all is well" before everything has answered
  const healthy = loaded && !hasCritical && bad === 0 && online === nodes.length;

  const shortcuts = [
    { href: "/admin/devices", label: msg("Devices"), icon: Cpu },
    { href: "/admin/zones", label: msg("Zones"), icon: MapPinned },
    { href: "/admin/cameras", label: msg("Cameras"), icon: Cctv },
    { href: "/admin/alert-rules", label: msg("Alert rules"), icon: SlidersHorizontal },
    { href: "/admin/users", label: msg("Users"), icon: Users },
    { href: "/admin/audit-log", label: msg("Audit log"), icon: ScrollText },
  ] as const;

  return (
    <>
      <Hero
        eyebrow={tr("Devices, alerts and the server at a glance.")}
        title={tr("Overview")}
        status={{
          icon: healthy ? CheckCircle2 : loaded || hasCritical ? ShieldAlert : LoaderCircle,
          ok: healthy || (!loaded && !hasCritical),
          text: hasCritical ? tr("Critical alerts need attention") : !loaded ? tr("Loading") : healthy ? tr("All systems running smoothly") : tr("Some items need attention"),
        }}
        stats={[
          { label: msg("Devices online"), value: devices.data ? `${online}/${nodes.length}` : "–", href: "/admin/devices" },
          { label: msg("Active alerts"), value: totalAlerts ?? "–", href: "/alerts" },
          { label: msg("Zones"), value: zones.data ? zones.data.length : "–", href: "/admin/zones" },
          { label: msg("Server warnings"), value: health.data ? bad : "–", href: "/admin/system" },
        ]}
      />

      <nav aria-label={tr("Quick actions")} className="mb-6 grid grid-cols-3 gap-3 lg:grid-cols-6">
        {shortcuts.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className="group flex min-w-0 flex-col items-center gap-2.5 rounded-xl border border-border/70 bg-card px-2 py-4 text-center text-sm font-semibold shadow-card transition-all hover:-translate-y-0.5 hover:border-primary/40"
          >
            <span aria-hidden className="grid size-11 place-items-center rounded-lg bg-accent text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
              <Icon className="size-5" />
            </span>
            <span className="max-w-full break-words">{tr(label)}</span>
          </Link>
        ))}
      </nav>

      {/* Main 2-Column Telemetry Grid */}
      <div className="mb-6 grid items-start gap-5 lg:grid-cols-2">
        {/* Devices Fleet */}
        <Section
          title="Devices"
          icon={Cpu}
          actions={
            <Link href="/admin/devices" className="inline-flex items-center gap-1 min-h-11 text-sm font-semibold text-primary underline-offset-4 hover:underline">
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
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-foreground/[0.035] px-3.5 py-3"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className={cn("size-2 shrink-0 rounded-full", n.online ? "bg-success" : "bg-danger")} />
                        <span className="break-words font-semibold">{pick(n)}</span>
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
          icon={Server}
          actions={
            <Link href="/admin/system" className="inline-flex items-center gap-1 min-h-11 text-sm font-semibold text-primary underline-offset-4 hover:underline">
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
                    <div key={k} className="rounded-lg bg-foreground/[0.035] p-3.5">
                      <div className="mb-1.5 flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-1.5 font-medium text-muted-foreground">
                          {k === "cpu_temp" ? <Thermometer className="size-3.5" /> : <Server className="size-3.5" />}
                          {tr(HEALTH[k])}
                        </span>
                        <span className="font-mono font-semibold">{metricLabel(k, item.value)}</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-foreground/[0.09]">
                        <div className={cn("h-full rounded-full transition-all duration-500", BAR_TONE[item.status])} style={{ width: `${metricPct(k, item.value)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>

                {/* Service Status Tiles */}
                <div className="grid gap-2 sm:grid-cols-2">
                  {serviceEntries.map(([k, item]) => (
                    <div key={k} className="flex items-center justify-between gap-2 flex-wrap rounded-lg bg-foreground/[0.035] px-3 py-2.5 text-xs">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        {k === "mqtt" ? <Radio className="size-3.5 text-muted-foreground" /> : <Database className="size-3.5 text-muted-foreground" />}
                        <span>{tr(HEALTH[k])}</span>
                      </span>
                      <HealthBadge status={item.status} />
                    </div>
                  ))}
                  <div className="flex items-center justify-between gap-2 flex-wrap rounded-lg bg-foreground/[0.035] px-3 py-2.5 text-xs">
                    <span className="truncate font-medium">{tr("Last backup")}</span>
                    {h.backup.finished_at ? <HealthBadge status={h.backup.status} /> : <Badge tone="rose">{tr("No backup found")}</Badge>}
                  </div>
                </div>
              </div>
            )}
          </Load>
        </Section>
      </div>
    </>
  );
}
