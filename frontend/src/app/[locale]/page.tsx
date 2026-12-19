"use client";

import { ArrowRight, Bell, Bird, Droplets, Home, Sprout } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart } from "@/components/charts";
import { Empty, Load, OnlineBadge, SeverityBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, Section, cn } from "@/components/ui";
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

function zoneStatusStyle(z: Zone): { stripe: string; cardExtra: string } {
  const theme = ZONE_THEMES[z.type];
  const node = z.nodes[0];
  if (!node) return { stripe: "bg-zinc-300", cardExtra: theme.cardBg };
  if (!node.online || node.state.tank === "low" || node.state.flow_fault) {
    return { stripe: "bg-rose-600", cardExtra: cn(theme.cardBg, "shf-card-alert border-rose-400") };
  }
  if ((node.state.failsafes?.length ?? 0) > 0 || (node.state.supply && !node.state.supply.mains)) {
    return { stripe: "bg-amber-500", cardExtra: cn(theme.cardBg, "border-amber-400") };
  }
  return { stripe: theme.stripe, cardExtra: theme.cardBg };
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
        const activeAlerts = alerts.data?.total ?? 0;
        const visible = filter === "all" ? list : list.filter((z) => z.type === filter);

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

        const alertItems = alerts.data?.items ?? [];
        const alertsBySeverity = [
          { label: tr("Critical"), value: alertItems.filter((a) => a.severity === "critical").length, color: "#e11d48" },
          { label: tr("Warning"), value: alertItems.filter((a) => a.severity === "warning").length, color: "#f59e0b" },
          { label: tr("Info"), value: alertItems.filter((a) => a.severity === "info").length, color: "#3b82f6" },
        ];

        return (
          <div className="space-y-5">
            {/* Compact KPI strip */}
            <div className="grid gap-3 sm:grid-cols-3">
              <Card className="border-l-4 border-l-primary p-4">
                <p className="text-xs font-medium text-zinc-500">{tr("Zones")}</p>
                <p className="mt-1 text-2xl font-bold tracking-tight tabular-nums text-zinc-950">{list.length}</p>
              </Card>
              <Card className="border-l-4 border-l-emerald-600 p-4">
                <p className="text-xs font-medium text-zinc-500">{tr("Devices online")}</p>
                <p className="mt-1 text-2xl font-bold tracking-tight tabular-nums text-zinc-950">
                  {onlineNodes} <span className="text-base font-medium text-zinc-400">/ {allNodes.length}</span>
                </p>
              </Card>
              <Card className={cn("border-l-4 p-4", activeAlerts > 0 ? "border-l-rose-600 shf-card-alert" : "border-l-emerald-600")}>
                <p className="text-xs font-medium text-zinc-500">{tr("Active alerts")}</p>
                <p className={cn("mt-1 text-2xl font-bold tracking-tight tabular-nums", activeAlerts > 0 ? "text-rose-700" : "text-emerald-700")}>
                  {activeAlerts}
                </p>
              </Card>
            </div>

            {/* Active alerts banner section */}
            {alerts.data && alerts.data.items.length > 0 && (
              <Section
                title="Active alerts"
                actions={
                  <Link href="/alerts" className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline">
                    {tr("View all")}
                    <ArrowRight className="size-3.5" />
                  </Link>
                }
                flush
              >
                <ul className="divide-y divide-zinc-100">
                  {alerts.data.items.slice(0, 5).map((a) => (
                    <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-5">
                      <div className="flex min-w-0 items-center gap-2.5">
                        <SeverityBadge severity={a.severity} />
                        <span className="truncate text-sm font-medium text-zinc-900">{pick(a.details, "title")}</span>
                      </div>
                      <span className="font-mono text-xs text-zinc-500 tabular-nums">{format.dateTime(a.raised_at)}</span>
                    </li>
                  ))}
                </ul>
              </Section>
            )}

            {/* Zone category filter bar with distinct zone colors */}
            <div className="flex flex-wrap items-center justify-between gap-3">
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
              {activeAlerts === 0 && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
                  <Bell className="size-3.5" />
                  {tr("No active alerts.")}
                </span>
              )}
            </div>

            {/* Zone cards with distinct color background per zone type */}
            {visible.length ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {visible.map((z) => {
                  const Icon = ZONE_ICONS[z.type];
                  const theme = ZONE_THEMES[z.type];
                  const primaryNode = z.nodes[0];
                  const r = primaryNode?.readings ?? {};
                  const { stripe, cardExtra } = zoneStatusStyle(z);
                  return (
                    <Link key={z.id} href={zoneHref(z)} className="group block">
                      <Card className={cn("flex h-full flex-col justify-between transition-all group-hover:-translate-y-0.5 group-hover:shadow-md", cardExtra)}>
                        <div className={cn("h-1.5 w-full", stripe)} />
                        <div className="flex flex-1 flex-col justify-between p-4">
                          <div>
                            <div className="flex items-start justify-between gap-2">
                              <div className="flex items-center gap-2.5">
                                <div className={cn("flex size-9 items-center justify-center rounded-xl", theme.iconBg)}>
                                  <Icon className="size-4" aria-hidden />
                                </div>
                                <div>
                                  <p className="font-semibold text-zinc-950 group-hover:text-primary">{pick(z)}</p>
                                  <p className="text-xs text-zinc-600">{tr(ZONE_TYPES[z.type])}</p>
                                </div>
                              </div>
                              {primaryNode && <OnlineBadge online={primaryNode.online} />}
                            </div>

                            <div className="mt-4 space-y-1.5 text-sm">
                              {z.type === "hydroponic" && z.hydro && (
                                <div className="flex flex-wrap gap-1.5 text-xs tabular-nums">
                                  <Badge className="bg-white/90">{`pH ${format.number(r.ph?.value, 2)}`}</Badge>
                                  <Badge className="bg-white/90">{`EC ${format.number(r.ec?.value, 2)} mS/cm`}</Badge>
                                  <Badge className="bg-white/90">{`${format.number(r.solution_temp?.value, 1)} °C`}</Badge>
                                  {primaryNode?.state.circulation && (
                                    <Badge tone={primaryNode.state.circulation.on ? "emerald" : "amber"}>
                                      {tr(CIRCULATION[primaryNode.state.circulation.state] ?? primaryNode.state.circulation.state)}
                                    </Badge>
                                  )}
                                </div>
                              )}
                              {z.type === "poultry" && (
                                <div className="flex flex-wrap gap-1.5 text-xs tabular-nums">
                                  <Badge className="bg-white/90">{`${format.number(r.temperature?.value, 1)} °C`}</Badge>
                                  <Badge className="bg-white/90">{`${format.number(r.humidity?.value, 0)} % RH`}</Badge>
                                  {r.brooder_temp && <Badge className="bg-white/90">{`${tr("Brooder")} ${format.number(r.brooder_temp.value, 1)} °C`}</Badge>}
                                </div>
                              )}
                              {z.type === "house" && z.outputs && (
                                <p className="text-xs font-medium text-zinc-700 tabular-nums">
                                  {tr("{on} of {total} outputs on", {
                                    on: z.outputs.filter((o) => o.on).length,
                                    total: z.outputs.length,
                                  })}
                                </p>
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
                            <span className="font-mono tabular-nums">{primaryNode ? format.seconds(primaryNode.last_seen_at) : tr("No device")}</span>
                            <span className="inline-flex items-center gap-1 font-semibold text-primary">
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

            {/* System Overview Graphs */}
            <div className="grid gap-4 lg:grid-cols-2">
              <BarMetricChart title="Devices online by area" data={devicesByArea} />
              <BarMetricChart title="Active alerts by severity" data={alertsBySeverity} />
            </div>
          </div>
        );
      }}
    </Load>
  );
}
