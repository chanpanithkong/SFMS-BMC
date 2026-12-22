"use client";

import { ArrowRight, Bell, CheckCircle2, Cpu, LayoutDashboard, Leaf, LoaderCircle, ShieldAlert } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Bars } from "@/components/charts";
import { Empty, Load, SeverityBadge } from "@/components/common";
import { Hero, PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { Card, cn } from "@/components/ui";
import { ZoneCard, zoneHealthy } from "@/components/zone-cards";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import type { Alert, Paged, Zone, ZoneType } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const TYPES: ZoneType[] = ["house", "poultry", "hydroponic", "irrigation"];

export default function DashboardPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const [filter, setFilter] = useState<"all" | ZoneType>("all");
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro.", "irrigation."]);
  const alerts = useApi<Paged<Alert>>("/alerts?active=true&page_size=50", ["alert."]);

  return (
    <Load of={zones}>
      {(all) => {
        const list = TYPES.flatMap((t) => all.filter((z) => z.type === t));
        const nodes = list.flatMap((z) => z.nodes);
        const online = nodes.filter((n) => n.online).length;
        const active = alerts.data?.total;
        const items = alerts.data?.items ?? [];
        const urgent = items.some((a) => a.severity === "critical" && !a.acked_at);
        const fine = active === 0 && online === nodes.length;
        const visible = filter === "all" ? list : list.filter((z) => z.type === filter);
        const present = TYPES.filter((t) => list.some((z) => z.type === t));

        return (
          <>
            <Hero
              title={tr("Smart Home and Farm")}
              status={{
                icon: active === undefined ? LoaderCircle : fine ? CheckCircle2 : ShieldAlert,
                ok: fine || active === undefined,
                urgent,
                text: active === undefined ? tr("Loading...") : fine ? tr("All systems normal") : tr("Attention required"),
              }}
              stats={[
                { label: msg("Devices online"), value: `${online}/${nodes.length}` },
                { label: msg("Healthy zones"), value: `${list.filter(zoneHealthy).length}/${list.length}` },
                { label: msg("Active alerts"), value: active ?? "–", href: "/alerts" },
              ]}
            />
            <div className="grid items-start gap-5 xl:grid-cols-12">
              <div className="grid gap-5 sm:grid-cols-2 xl:order-last xl:col-span-4 xl:grid-cols-1">
                <Card className="p-4 sm:p-5">
                  <div className="mb-2 flex items-center gap-3">
                    <span aria-hidden className={cn("grid size-9 place-items-center rounded-lg", active ? "bg-danger-soft text-danger" : "bg-success-soft text-success")}>
                      <Bell className="size-5" />
                    </span>
                    <h2 className="flex-1 text-base font-bold">{tr("Active alerts")}</h2>
                    <Link href="/alerts" className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline">
                      {tr("View all")}
                      <ArrowRight className="size-4" aria-hidden />
                    </Link>
                  </div>
                  {items.length > 0 ? (
                    <ul className="divide-y divide-border/70">
                      {items.slice(0, 4).map((a) => (
                        <li key={a.id} className="py-3 last:pb-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <SeverityBadge severity={a.severity} />
                            <span className="text-xs text-muted-foreground tabular-nums">{format.dateTime(a.raised_at)}</span>
                          </div>
                          <p className="mt-1.5 text-sm font-semibold">{pick(a.details, "title")}</p>
                          {a.acked_at && <p className="text-xs text-muted-foreground">{tr("Acknowledged")}</p>}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    active === 0 && <Empty icon={CheckCircle2} text="No active alerts." />
                  )}
                </Card>
                <div className="hidden sm:block">
                <Bars
                  title="Devices online by area"
                  icon={Cpu}
                  data={present.map((t) => {
                    const own = list.filter((z) => z.type === t).flatMap((z) => z.nodes);
                    const on = own.filter((n) => n.online).length;
                    return { label: tr(PLACES[t].label), value: on, max: own.length, color: PLACES[t].solid, detail: `${on} / ${own.length}` };
                  })}
                />
                </div>
              </div>

              <div className="min-w-0 xl:col-span-8">
                <div role="group" aria-label={tr("Zones")} className="mb-4 flex flex-wrap gap-2">
                  {(["all", ...present] as const).map((key) => {
                    const on = filter === key;
                    const Icon = key === "all" ? LayoutDashboard : PLACES[key].icon;
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setFilter(key)}
                        aria-pressed={on}
                        className={cn("inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full px-4 text-sm font-semibold transition-colors", on ? "bg-primary text-primary-foreground shadow-sm" : "bg-card text-foreground shadow-card hover:bg-accent")}
                      >
                        <Icon className={cn("size-4", !on && key !== "all" && PLACES[key].tone.split(" ")[1])} />
                        {key === "all" ? tr("All zones") : tr(PLACES[key].label)}
                        <span className={cn("text-xs tabular-nums", on ? "" : "text-muted-foreground")}>{key === "all" ? list.length : list.filter((z) => z.type === key).length}</span>
                      </button>
                    );
                  })}
                </div>
                {visible.length ? (
                  <div className="grid gap-4 md:grid-cols-2">
                    {visible.map((z) => (
                      <ZoneCard key={z.id} zone={z} />
                    ))}
                  </div>
                ) : (
                  <Card>
                    <Empty icon={Leaf} text="No zones yet." />
                  </Card>
                )}
              </div>
            </div>
          </>
        );
      }}
    </Load>
  );
}
