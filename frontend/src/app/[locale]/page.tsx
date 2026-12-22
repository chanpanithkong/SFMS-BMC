"use client";

import {
  Activity,
  ArrowRight,
  Bell,
  Bird,
  CheckCircle2,
  Cpu,
  Droplets,
  Home,
  Layers,
  ShieldAlert,
  Sprout,
  Wifi,
  Zap,
} from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart } from "@/components/charts";
import { Empty, Load, OnlineBadge, SeverityBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { CIRCULATION, ZONE_TYPES } from "@/lib/labels";
import type { Alert, Paged, Zone, ZoneType } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

const ZONE_ICONS = { house: Home, poultry: Bird, hydroponic: Sprout, irrigation: Droplets };

const FILTERS: readonly ["all" | ZoneType, string][] = [
  ["all", msg("All zones")],
  ["house", msg("House")],
  ["poultry", msg("Poultry")],
  ["hydroponic", msg("Hydroponics")],
  ["irrigation", msg("Irrigation")],
];

function zoneHref(z: Zone) {
  if (z.type === "house") return "/house";
  if (z.type === "poultry") return `/poultry/${z.id}`;
  if (z.type === "hydroponic") return `/hydroponics/${z.id}`;
  return `/irrigation/${z.id}`;
}

function zoneStatusStyle(z: Zone): { stripe: string; cardExtra: string; healthy: boolean } {
  const theme = ZONE_THEMES[z.type];
  const node = z.nodes[0];
  if (!node) return { stripe: "bg-zinc-300", cardExtra: theme.cardBg, healthy: true };
  if (!node.online || node.state.tank === "low" || node.state.flow_fault) {
    return { stripe: "bg-rose-600", cardExtra: cn(theme.cardBg, "shf-card-alert border-rose-400"), healthy: false };
  }
  if ((node.state.failsafes?.length ?? 0) > 0 || (node.state.supply && !node.state.supply.mains)) {
    return { stripe: "bg-amber-500", cardExtra: cn(theme.cardBg, "border-amber-400"), healthy: false };
  }
  return { stripe: theme.stripe, cardExtra: theme.cardBg, healthy: true };
}

function HealthRing({ percent, tone }: { percent: number; tone: "emerald" | "amber" | "rose" }) {
  const r = 32;
  const c = 2 * Math.PI * r;
  const offset = c - (Math.min(100, Math.max(0, percent)) / 100) * c;
  const stroke = tone === "rose" ? "stroke-rose-300" : tone === "amber" ? "stroke-amber-300" : "stroke-emerald-300";
  return (
    <div className="relative flex size-20 shrink-0 items-center justify-center sm:size-22">
      <svg className="size-full -rotate-90" viewBox="0 0 80 80" aria-hidden>
        <circle cx="40" cy="40" r={r} fill="none" stroke="rgba(255,255,255,0.18)" strokeWidth="7" />
        <circle
          cx="40"
          cy="40"
          r={r}
          fill="none"
          className={cn("transition-all duration-700", stroke)}
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
        />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center text-white">
        <span className="font-mono text-base font-bold leading-none tabular-nums">{`${percent}%`}</span>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const [filter, setFilter] = useState<"all" | ZoneType>("all");
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro.", "irrigation."]);
  const alerts = useApi<Paged<Alert>>("/alerts?active=true&page_size=50", ["alert."]);

  return (
    <Load of={zones}>
      {(list) => {
        const allNodes = list.flatMap((z) => z.nodes);
        const onlineNodes = allNodes.filter((n) => n.online).length;
        const onlinePct = allNodes.length ? Math.round((onlineNodes / allNodes.length) * 100) : 100;
        const activeAlerts = alerts.data?.total ?? 0;
        const alertItems = alerts.data?.items ?? [];
        const hasCritical = alertItems.some((a) => a.severity === "critical");
        const healthyZones = list.filter((z) => zoneStatusStyle(z).healthy).length;
        const visible = filter === "all" ? list : list.filter((z) => z.type === filter);

        const heroTone: "emerald" | "amber" | "rose" =
          hasCritical ? "rose" : activeAlerts > 0 || onlineNodes < allNodes.length ? "amber" : "emerald";

        const zoneColors: Record<ZoneType, string> = {
          house: "#4f46e5",
          poultry: "#f59e0b",
          hydroponic: "#10b981",
          irrigation: "#0284c7",
        };
        const devicesByArea = (["house", "poultry", "hydroponic", "irrigation"] as const)
          .filter((t) => list.some((z) => z.type === t))
          .map((t) => {
            const areaNodes = list.filter((z) => z.type === t).flatMap((z) => z.nodes);
            const onCount = areaNodes.filter((n) => n.online).length;
            return {
              label: tr(ZONE_TYPES[t]),
              value: onCount,
              color: zoneColors[t],
              detail: `${onCount} / ${areaNodes.length}`,
            };
          });

        const alertsBySeverity = [
          { label: tr("Critical"), value: alertItems.filter((a) => a.severity === "critical").length, color: "#e11d48" },
          { label: tr("Warning"), value: alertItems.filter((a) => a.severity === "warning").length, color: "#f59e0b" },
          { label: tr("Info"), value: alertItems.filter((a) => a.severity === "info").length, color: "#3b82f6" },
        ];

        return (
          <div className="space-y-5">
            {/* Row 1: 12-col Bento Hero (8) + Active Alerts Panel (4) */}
            <div className="grid items-stretch gap-4 xl:grid-cols-12">
              <div
                className={cn(
                  "relative flex flex-col justify-between overflow-hidden rounded-3xl p-5 text-white shadow-lg xl:col-span-8",
                  heroTone === "rose"
                    ? "bg-gradient-to-br from-rose-700 via-rose-800 to-slate-900"
                    : heroTone === "amber"
                      ? "bg-gradient-to-br from-amber-600 via-teal-800 to-slate-900"
                      : "bg-gradient-to-br from-emerald-700 via-teal-700 to-cyan-800"
                )}
              >
                <div className="pointer-events-none absolute -right-12 -top-12 size-44 rounded-full bg-white/10 blur-2xl" />
                <div className="pointer-events-none absolute -bottom-14 left-1/3 size-48 rounded-full bg-emerald-300/10 blur-3xl" />

                <div className="relative flex items-center justify-between gap-4">
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold backdrop-blur-sm">
                      <span className={cn("size-2 rounded-full animate-pulse", heroTone === "rose" ? "bg-rose-300" : "bg-emerald-300")} />
                      {heroTone === "emerald" ? tr("All systems normal") : tr("Attention required")}
                    </div>
                    <h1 className="text-xl font-bold tracking-tight sm:text-2xl">{tr("Smart Home and Farm")}</h1>
                    <p className="text-sm text-white/80">
                      {tr("{online} of {total} devices online across {zones} zones", {
                        online: onlineNodes,
                        total: allNodes.length,
                        zones: list.length,
                      })}
                    </p>
                  </div>
                  <HealthRing percent={onlinePct} tone={heroTone} />
                </div>

                <div className="relative mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                  <div className="rounded-2xl border border-white/15 bg-white/10 p-3 backdrop-blur-md">
                    <div className="flex items-center justify-between text-xs text-white/75">
                      <span>{tr("Zones")}</span>
                      <Layers className="size-3.5" />
                    </div>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums">{list.length}</p>
                  </div>
                  <div className="rounded-2xl border border-white/15 bg-white/10 p-3 backdrop-blur-md">
                    <div className="flex items-center justify-between text-xs text-white/75">
                      <span>{tr("Devices online")}</span>
                      <Cpu className="size-3.5" />
                    </div>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums">
                      {onlineNodes}
                      <span className="text-sm font-normal text-white/70">{` / ${allNodes.length}`}</span>
                    </p>
                  </div>
                  <div className="rounded-2xl border border-white/15 bg-white/10 p-3 backdrop-blur-md">
                    <div className="flex items-center justify-between text-xs text-white/75">
                      <span>{tr("Healthy zones")}</span>
                      <Activity className="size-3.5" />
                    </div>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums">
                      {healthyZones}
                      <span className="text-sm font-normal text-white/70">{` / ${list.length}`}</span>
                    </p>
                  </div>
                  <Link
                    href="/alerts"
                    className="rounded-2xl border border-white/15 bg-white/10 p-3 backdrop-blur-md transition-colors hover:bg-white/20"
                  >
                    <div className="flex items-center justify-between text-xs text-white/75">
                      <span>{tr("Active alerts")}</span>
                      {activeAlerts > 0 ? <ShieldAlert className="size-3.5 text-rose-200" /> : <CheckCircle2 className="size-3.5 text-emerald-200" />}
                    </div>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums">{activeAlerts}</p>
                  </Link>
                </div>
              </div>

              {/* Right Bento Panel: Active Alerts Spotlight */}
              <Card className={cn("flex flex-col justify-between p-4 xl:col-span-4", activeAlerts > 0 && "border-rose-300")}>
                <div className="flex items-center justify-between gap-2 border-b border-zinc-100 pb-3">
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        "flex size-8 items-center justify-center rounded-xl",
                        activeAlerts > 0 ? "bg-rose-100 text-rose-700" : "bg-emerald-100 text-emerald-700"
                      )}
                    >
                      <Bell className="size-4" />
                    </span>
                    <div>
                      <h2 className="text-sm font-bold text-zinc-950">{tr("Active alerts")}</h2>
                      <p className="font-mono text-xs text-zinc-500 tabular-nums">{`${activeAlerts}`}</p>
                    </div>
                  </div>
                  <Link href="/alerts" className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline">
                    {tr("View all")}
                    <ArrowRight className="size-3.5" />
                  </Link>
                </div>

                {alertItems.length > 0 ? (
                  <ul className="mt-2 flex-1 divide-y divide-zinc-100">
                    {alertItems.slice(0, 4).map((a) => (
                      <li key={a.id} className="flex items-center justify-between gap-2 py-2">
                        <div className="flex min-w-0 items-center gap-2">
                          <SeverityBadge severity={a.severity} />
                          <span className="truncate text-xs font-medium text-zinc-900">{pick(a.details, "title")}</span>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] text-zinc-500 tabular-nums">{format.dateTime(a.raised_at)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <div className="flex flex-1 flex-col items-center justify-center py-6 text-center">
                    <div className="flex size-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                      <CheckCircle2 className="size-6" />
                    </div>
                    <p className="mt-2.5 text-sm font-semibold text-zinc-900">{tr("No active alerts.")}</p>
                    <p className="mt-0.5 text-xs text-zinc-500">{tr("All systems normal")}</p>
                  </div>
                )}
              </Card>
            </div>

            {/* Row 2: Zones Workspace (8 cols) + Live Charts Sidebar (4 cols) */}
            <div className="grid items-start gap-5 xl:grid-cols-12">
              <div className="space-y-4 xl:col-span-8">
                {/* Filter Bar */}
                <div className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-0.5">
                  {FILTERS.map(([key, label]) => {
                    const selected = filter === key;
                    const count = key === "all" ? list.length : list.filter((z) => z.type === key).length;
                    const idleStyle = key === "all" ? "border-zinc-200 bg-white text-zinc-700 hover:border-zinc-400" : ZONE_THEMES[key].pillIdle;
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setFilter(key)}
                        aria-pressed={selected}
                        className={cn(
                          "inline-flex min-h-[38px] shrink-0 items-center gap-2 rounded-xl border px-3.5 py-1.5 text-xs font-semibold transition-all",
                          selected ? "border-primary bg-primary text-primary-foreground shadow-sm" : idleStyle
                        )}
                      >
                        <span>{tr(label)}</span>
                        <span
                          className={cn(
                            "rounded-full px-1.5 py-0.5 font-mono text-[11px] tabular-nums",
                            selected ? "bg-white/20 text-white" : "bg-white/80 text-zinc-700"
                          )}
                        >
                          {count}
                        </span>
                      </button>
                    );
                  })}
                </div>

                {/* Balanced 2-Column Zone Cards Grid */}
                {visible.length ? (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {visible.map((z) => {
                      const Icon = ZONE_ICONS[z.type];
                      const theme = ZONE_THEMES[z.type];
                      const primaryNode = z.nodes[0];
                      const r = primaryNode?.readings ?? {};
                      const { stripe, cardExtra } = zoneStatusStyle(z);
                      const houseOn = z.outputs ? z.outputs.filter((o) => o.on).length : 0;
                      const houseTotal = z.outputs ? z.outputs.length : 0;
                      const housePct = houseTotal ? Math.round((houseOn / houseTotal) * 100) : 0;

                      return (
                        <Link key={z.id} href={zoneHref(z)} className="group block">
                          <Card className={cn("flex h-full flex-col justify-between transition-all duration-200 group-hover:-translate-y-1 group-hover:shadow-lg", cardExtra)}>
                            <div className={cn("h-1.5 w-full", stripe)} />
                            <div className="flex flex-1 flex-col justify-between p-4">
                              <div>
                                <div className="flex items-start justify-between gap-2">
                                  <div className="flex items-center gap-2.5">
                                    <div className={cn("flex size-10 items-center justify-center rounded-xl shadow-sm", theme.iconBg)}>
                                      <Icon className="size-5" aria-hidden />
                                    </div>
                                    <div className="min-w-0">
                                      <p className="truncate font-semibold text-zinc-950 transition-colors group-hover:text-primary">{pick(z)}</p>
                                      <p className="text-xs text-zinc-600">{tr(ZONE_TYPES[z.type])}</p>
                                    </div>
                                  </div>
                                  {primaryNode && <OnlineBadge online={primaryNode.online} />}
                                </div>

                                <div className="mt-4 space-y-2 text-sm">
                                  {z.type === "hydroponic" && z.hydro && (
                                    <>
                                      <div className="grid grid-cols-3 gap-1.5 text-center">
                                        <div className="rounded-xl bg-white/85 px-2 py-1.5 shadow-sm">
                                          <p className="text-[10px] font-medium text-zinc-500">{"pH"}</p>
                                          <p className="font-mono text-sm font-bold text-zinc-900 tabular-nums">{format.number(r.ph?.value, 2)}</p>
                                        </div>
                                        <div className="rounded-xl bg-white/85 px-2 py-1.5 shadow-sm">
                                          <p className="text-[10px] font-medium text-zinc-500">{"EC"}</p>
                                          <p className="font-mono text-sm font-bold text-zinc-900 tabular-nums">{format.number(r.ec?.value, 2)}</p>
                                        </div>
                                        <div className="rounded-xl bg-white/85 px-2 py-1.5 shadow-sm">
                                          <p className="text-[10px] font-medium text-zinc-500">{"°C"}</p>
                                          <p className="font-mono text-sm font-bold text-zinc-900 tabular-nums">{format.number(r.solution_temp?.value, 1)}</p>
                                        </div>
                                      </div>
                                      <div className="flex flex-wrap gap-1.5 text-xs">
                                        {primaryNode?.state.circulation && (
                                          <Badge tone={primaryNode.state.circulation.on ? "emerald" : "amber"}>
                                            {tr(CIRCULATION[primaryNode.state.circulation.state] ?? primaryNode.state.circulation.state)}
                                          </Badge>
                                        )}
                                        {primaryNode?.state.supply && !primaryNode.state.supply.mains && (
                                          <Badge tone="amber">
                                            <Zap className="size-3" />
                                            {tr("Battery")}
                                          </Badge>
                                        )}
                                      </div>
                                    </>
                                  )}

                                  {z.type === "poultry" && (
                                    <div className="grid grid-cols-3 gap-1.5 text-center">
                                      <div className="rounded-xl bg-white/85 px-2 py-1.5 shadow-sm">
                                        <p className="text-[10px] font-medium text-zinc-500">{"°C"}</p>
                                        <p className="font-mono text-sm font-bold text-zinc-900 tabular-nums">{format.number(r.temperature?.value, 1)}</p>
                                      </div>
                                      <div className="rounded-xl bg-white/85 px-2 py-1.5 shadow-sm">
                                        <p className="text-[10px] font-medium text-zinc-500">{"% RH"}</p>
                                        <p className="font-mono text-sm font-bold text-zinc-900 tabular-nums">{format.number(r.humidity?.value, 0)}</p>
                                      </div>
                                      <div className="rounded-xl bg-white/85 px-2 py-1.5 shadow-sm">
                                        <p className="truncate text-[10px] font-medium text-zinc-500">{tr("Brooder")}</p>
                                        <p className="font-mono text-sm font-bold text-zinc-900 tabular-nums">{format.number(r.brooder_temp?.value, 1)}</p>
                                      </div>
                                    </div>
                                  )}

                                  {z.type === "house" && z.outputs && (
                                    <div className="rounded-xl bg-white/85 p-2.5 shadow-sm">
                                      <div className="mb-1.5 flex items-center justify-between text-xs font-medium text-zinc-700 tabular-nums">
                                        <span>{tr("{on} of {total} outputs on", { on: houseOn, total: houseTotal })}</span>
                                        <span className="font-mono">{`${housePct}%`}</span>
                                      </div>
                                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-200">
                                        <div className="h-full rounded-full bg-indigo-500 transition-all duration-500" style={{ width: `${housePct}%` }} />
                                      </div>
                                    </div>
                                  )}

                                  {z.type === "irrigation" && z.irrigation && (
                                    <div className="flex flex-wrap gap-1.5 text-xs tabular-nums">
                                      <Badge className="bg-white/90">{tr("{count} beds", { count: z.irrigation.beds.length })}</Badge>
                                      {z.irrigation.beds.some((b) => b.valve_on) && <Badge tone="emerald">{tr("Watering")}</Badge>}
                                      {z.irrigation.status.rain && <Badge tone="blue">{tr("Rain")}</Badge>}
                                    </div>
                                  )}
                                </div>
                              </div>

                              <div className="mt-4 flex items-center justify-between border-t border-black/10 pt-3 text-xs text-zinc-600">
                                <span className="inline-flex items-center gap-1.5 font-mono tabular-nums">
                                  {typeof primaryNode?.heartbeat?.rssi === "number" && <Wifi className="size-3 text-zinc-500" />}
                                  {primaryNode ? format.seconds(primaryNode.last_seen_at) : tr("No device")}
                                </span>
                                <span className="inline-flex items-center gap-1 font-semibold text-primary transition-transform group-hover:translate-x-0.5">
                                  {tr("Open")}
                                  <ArrowRight className="size-3.5" />
                                </span>
                              </div>
                            </div>
                          </Card>
                        </Link>
                      );
                    })}
                  </div>
                ) : (
                  <Card>
                    <Empty text="No zones yet." />
                  </Card>
                )}
              </div>

              {/* Right Sidebar: Live System Charts */}
              <div className="grid gap-4 sm:grid-cols-2 xl:col-span-4 xl:grid-cols-1">
                <BarMetricChart title="Devices online by area" data={devicesByArea} />
                <BarMetricChart title="Active alerts by severity" data={alertsBySeverity} />
              </div>
            </div>
          </div>
        );
      }}
    </Load>
  );
}
