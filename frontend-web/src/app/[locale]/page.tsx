"use client";

import { BellRing, CheckCircle2, Cpu, Droplets, Egg, House, LayoutDashboard, MapPinned, Sprout } from "lucide-react";
import React, { useState } from "react";
import { AlertList } from "@/components/alert-list";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { CoopCard, HouseZone } from "@/components/farm";
import { ZoneCard } from "@/components/hydro";
import { GardenCard } from "@/components/irrigation";
import { useApi } from "@/components/live";
import { Badge, PageHeader, Section, StatCard, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import type { Alert, Paged, Zone, ZoneType } from "@/lib/types";

export default function DashboardPage() {
  const { tr } = useAuth();
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro.", "irrigation."]);
  const alerts = useApi<Paged<Alert>>("/alerts?page_size=5", ["alert."]);
  const [filter, setFilter] = useState<"all" | ZoneType>("all");

  const allZones = zones.data ?? [];
  const allNodes = allZones.flatMap((z) => z.nodes ?? []);
  const onlineNodes = allNodes.filter((n) => n.online).length;
  const activeAlerts = alerts.data?.total ?? 0;

  const tabs: { key: "all" | ZoneType; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: "all", label: msg("All"), icon: LayoutDashboard },
    { key: "house", label: msg("House"), icon: House },
    { key: "poultry", label: msg("Poultry"), icon: Egg },
    { key: "hydroponic", label: msg("Hydroponics"), icon: Sprout },
    { key: "irrigation", label: msg("Irrigation"), icon: Droplets },
  ];

  return (
    <>
      <PageHeader title="Dashboard" subtitle="The current state of all zones and the alerts that need attention." icon={LayoutDashboard} />

      {/* Summary KPI Row */}
      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        <StatCard
          label="Zones"
          value={zones.data ? allZones.length : "–"}
          icon={<MapPinned className="size-4" />}
          accent="info"
        />
        <StatCard
          label="Devices online"
          value={zones.data ? `${onlineNodes} / ${allNodes.length}` : "–"}
          icon={<Cpu className="size-4" />}
          accent={allNodes.length > 0 && onlineNodes < allNodes.length ? "danger" : "success"}
        />
        <StatCard
          label="Active alerts"
          value={alerts.data ? activeAlerts : "–"}
          icon={<BellRing className="size-4" />}
          accent={activeAlerts > 0 ? "danger" : "success"}
        />
      </div>

      {/* Alerts Section — compact green strip when clear, full list when active */}
      {alerts.data && alerts.data.items.length === 0 ? (
        <div className="mb-6 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/5 px-4 py-3 text-sm">
          <span className="inline-flex items-center gap-2 font-medium text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="size-4" />
            {tr("No active alerts.")}
          </span>
          <Link href="/alerts" className="text-sm font-medium text-primary underline-offset-4 hover:underline">
            {tr("All alerts")}
          </Link>
        </div>
      ) : (
        <Section
          title="Active alerts"
          flush
          className="mb-6"
          actions={
            <Link href="/alerts" className="text-sm font-medium text-primary underline-offset-4 hover:underline">
              {tr("All alerts")}
              {alerts.data && alerts.data.total > 5 ? ` (${alerts.data.total})` : ""}
            </Link>
          }
        >
          <Load of={alerts}>{(d) => <AlertList alerts={d.items} empty="No active alerts." onChange={alerts.reload} />}</Load>
        </Section>
      )}

      {/* Zone Filter Bar */}
      {allZones.length > 0 && (
        <div className="mb-5 flex flex-wrap gap-2">
          {tabs.map(({ key, label, icon: Icon }) => {
            const count = key === "all" ? allZones.length : allZones.filter((z) => z.type === key).length;
            if (key !== "all" && count === 0) return null;
            const active = filter === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-sm font-medium transition-all",
                  active
                    ? "border-primary bg-primary text-primary-foreground shadow-sm"
                    : "border-border bg-card text-muted-foreground hover:border-primary/40 hover:text-foreground"
                )}
              >
                <Icon className="size-3.5" />
                {tr(label)}
                <span className={cn("ml-0.5 rounded-full px-1.5 py-0.2 text-xs", active ? "bg-primary-foreground/20 text-primary-foreground" : "bg-muted text-muted-foreground")}>
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      )}

      <Load of={zones}>
        {(all) => {
          if (!all.length) return <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />;
          const houseCards = all.filter((z) => z.type === "house").map((z) => <HouseZone key={z.id} zone={z} onChange={zones.reload} />);
          const poultryCards = all.flatMap((z) => (z.poultry ? [<CoopCard key={z.id} zone={z.poultry} />] : []));
          const hydroCards = all.flatMap((z) => (z.hydro ? [<ZoneCard key={z.id} zone={z.hydro} />] : []));
          const irrigationCards = all.flatMap((z) => (z.irrigation ? [<GardenCard key={z.id} zone={z.irrigation} onChange={zones.reload} />] : []));

          const group = (title: string, icon: React.ReactNode, cards: React.ReactNode[], singleCol = false) =>
            cards.length > 0 && (
              <section className={singleCol ? "" : "mb-6"}>
                <div className="mb-3 flex items-center gap-2">
                  <span className="flex size-7 items-center justify-center rounded-lg bg-primary/10 text-primary">{icon}</span>
                  <h2 className="text-base font-semibold">{tr(title)}</h2>
                  <Badge tone="slate">{cards.length}</Badge>
                </div>
                <div className={cn("grid items-start gap-4", !singleCol && "xl:grid-cols-2")}>{cards}</div>
              </section>
            );

          const pairHousePoultry = filter === "all" && houseCards.length === 1 && poultryCards.length === 1;

          return (
            <>
              {pairHousePoultry ? (
                <div className="mb-6 grid items-start gap-4 xl:grid-cols-2">
                  {group(msg("House"), <House className="size-4" />, houseCards, true)}
                  {group(msg("Poultry"), <Egg className="size-4" />, poultryCards, true)}
                </div>
              ) : (
                <>
                  {(filter === "all" || filter === "house") && group(msg("House"), <House className="size-4" />, houseCards)}
                  {(filter === "all" || filter === "poultry") && group(msg("Poultry"), <Egg className="size-4" />, poultryCards)}
                </>
              )}
              {(filter === "all" || filter === "hydroponic") && group(msg("Hydroponic zones"), <Sprout className="size-4" />, hydroCards)}
              {(filter === "all" || filter === "irrigation") && group(msg("Irrigation"), <Droplets className="size-4" />, irrigationCards)}
            </>
          );
        }}
      </Load>
    </>
  );
}
