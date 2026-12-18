"use client";

import { ArrowRight, Bell, Bird, Droplets, Home, LayoutDashboard, Sprout } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load, OnlineBadge, SeverityBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader, Section } from "@/components/ui";
import { Link } from "@/i18n/routing";
import { CIRCULATION, ZONE_TYPES } from "@/lib/labels";
import type { Alert, Paged, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const ZONE_ICONS = { house: Home, poultry: Bird, hydroponic: Sprout, irrigation: Droplets };

function zoneHref(z: Zone) {
  if (z.type === "house") return "/house";
  if (z.type === "poultry") return `/poultry/${z.id}`;
  if (z.type === "hydroponic") return `/hydroponics/${z.id}`;
  return `/irrigation/${z.id}`;
}

export default function DashboardPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro.", "irrigation."]);
  const alerts = useApi<Paged<Alert>>("/alerts?active=true&page_size=5", ["alert."]);

  return (
    <>
      <PageHeader
        title={tr("Dashboard")}
        subtitle={tr("Live read-only overview of all zones and active alerts.")}
        icon={LayoutDashboard}
      />

      <Load of={zones}>
        {(list) => {
          const allNodes = list.flatMap((z) => z.nodes);
          const onlineNodes = allNodes.filter((n) => n.online).length;
          const activeAlerts = alerts.data?.total ?? 0;

          return (
            <div className="space-y-6">
              {/* KPI summary */}
              <div className="grid gap-4 sm:grid-cols-3">
                <Card className="p-4">
                  <p className="text-xs font-medium text-muted-foreground">{tr("Zones")}</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">{list.length}</p>
                </Card>
                <Card className="p-4">
                  <p className="text-xs font-medium text-muted-foreground">{tr("Devices online")}</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">
                    {onlineNodes} / {allNodes.length}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-xs font-medium text-muted-foreground">{tr("Active alerts")}</p>
                  <p className={`mt-1 text-2xl font-semibold tabular-nums ${activeAlerts > 0 ? "text-danger" : "text-success"}`}>
                    {activeAlerts}
                  </p>
                </Card>
              </div>

              {/* Active alerts */}
              <Section
                title="Active alerts"
                actions={
                  <Link href="/alerts" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
                    {tr("View all")}
                    <ArrowRight className="size-3.5" />
                  </Link>
                }
                flush
              >
                {alerts.data?.items.length ? (
                  <ul className="divide-y divide-border">
                    {alerts.data.items.map((a) => (
                      <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-5">
                        <div className="flex min-w-0 items-center gap-2.5">
                          <SeverityBadge severity={a.severity} />
                          <span className="truncate text-sm font-medium">{pick(a.details, "title")}</span>
                        </div>
                        <span className="text-xs text-muted-foreground tabular-nums">{format.dateTime(a.raised_at)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <div className="flex items-center justify-center gap-2 p-6 text-sm text-muted-foreground">
                    <Bell className="size-4 text-success" />
                    {tr("No active alerts.")}
                  </div>
                )}
              </Section>

              {/* Zones grid */}
              <div>
                <h2 className="mb-3 text-sm font-semibold">{tr("Zones")}</h2>
                {list.length ? (
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    {list.map((z) => {
                      const Icon = ZONE_ICONS[z.type];
                      const primaryNode = z.nodes[0];
                      const r = primaryNode?.readings ?? {};
                      return (
                        <Link key={z.id} href={zoneHref(z)} className="group block">
                          <Card className="flex h-full flex-col justify-between p-4 transition-colors group-hover:border-primary/50">
                            <div>
                              <div className="flex items-start justify-between gap-2">
                                <div className="flex items-center gap-2.5">
                                  <div className="flex size-9 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                                    <Icon className="size-4" aria-hidden />
                                  </div>
                                  <div>
                                    <p className="font-semibold group-hover:text-primary">{pick(z)}</p>
                                    <p className="text-xs text-muted-foreground">{tr(ZONE_TYPES[z.type])}</p>
                                  </div>
                                </div>
                                {primaryNode && <OnlineBadge online={primaryNode.online} />}
                              </div>

                              {/* Zone-type live snippet */}
                              <div className="mt-4 space-y-1.5 text-sm">
                                {z.type === "hydroponic" && z.hydro && (
                                  <div className="flex flex-wrap gap-2 text-xs tabular-nums">
                                    <Badge>{`pH ${format.number(r.ph?.value, 2)}`}</Badge>
                                    <Badge>{`EC ${format.number(r.ec?.value, 2)} mS/cm`}</Badge>
                                    <Badge>{`${format.number(r.solution_temp?.value, 1)} °C`}</Badge>
                                    {primaryNode?.state.circulation && (
                                      <Badge tone={primaryNode.state.circulation.on ? "emerald" : "amber"}>
                                        {tr(CIRCULATION[primaryNode.state.circulation.state] ?? primaryNode.state.circulation.state)}
                                      </Badge>
                                    )}
                                  </div>
                                )}
                                {z.type === "poultry" && (
                                  <div className="flex flex-wrap gap-2 text-xs tabular-nums">
                                    <Badge>{`${format.number(r.temperature?.value, 1)} °C`}</Badge>
                                    <Badge>{`${format.number(r.humidity?.value, 0)} % RH`}</Badge>
                                    {r.brooder_temp && <Badge>{`${tr("Brooder")} ${format.number(r.brooder_temp.value, 1)} °C`}</Badge>}
                                  </div>
                                )}
                                {z.type === "house" && z.outputs && (
                                  <p className="text-xs text-muted-foreground tabular-nums">
                                    {tr("{on} of {total} outputs on", {
                                      on: z.outputs.filter((o) => o.on).length,
                                      total: z.outputs.length,
                                    })}
                                  </p>
                                )}
                                {z.type === "irrigation" && z.irrigation && (
                                  <div className="flex flex-wrap gap-2 text-xs tabular-nums">
                                    <Badge>{tr("{count} beds", { count: z.irrigation.beds.length })}</Badge>
                                    {z.irrigation.beds.some((b) => b.valve_on) && <Badge tone="emerald">{tr("Watering")}</Badge>}
                                    {z.irrigation.status.rain && <Badge tone="blue">{tr("Rain")}</Badge>}
                                  </div>
                                )}
                              </div>
                            </div>

                            <div className="mt-4 flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
                              <span>{primaryNode ? format.seconds(primaryNode.last_seen_at) : tr("No device")}</span>
                              <span className="inline-flex items-center gap-1 font-medium text-primary">
                                {tr("Open")}
                                <ArrowRight className="size-3.5" />
                              </span>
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
            </div>
          );
        }}
      </Load>
    </>
  );
}
