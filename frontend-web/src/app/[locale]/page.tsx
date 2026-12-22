"use client";

import { BellRing, CheckCircle2, ChevronRight, LayoutDashboard, LoaderCircle, TriangleAlert } from "lucide-react";
import React, { useState } from "react";
import { AlertList } from "@/components/alert-list";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { CoopCard, HouseZone } from "@/components/farm";
import { ZoneCard } from "@/components/hydro";
import { GardenCard } from "@/components/irrigation";
import { GroupTitle, Hero, PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { Card, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import type { Alert, Paged, Zone, ZoneType } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export default function DashboardPage() {
  const { tr, user } = useAuth();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro.", "irrigation."]);
  const alerts = useApi<Paged<Alert>>("/alerts?page_size=5", ["alert."]);
  const [filter, setFilter] = useState<"all" | ZoneType>("all");

  const allZones = zones.data ?? [];
  const allNodes = allZones.flatMap((z) => z.nodes ?? []);
  const onlineNodes = allNodes.filter((n) => n.online).length;
  const activeAlerts = alerts.data?.total ?? 0;

  const hour = Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Phnom_Penh", hour: "2-digit", hourCycle: "h23" }).format(new Date()));
  const greeting = hour < 12 ? tr("Good morning") : hour < 18 ? tr("Good afternoon") : tr("Good evening");
  const loaded = !!zones.data && !!alerts.data;
  const fine = loaded && activeAlerts === 0 && onlineNodes === allNodes.length;
  const types = (Object.keys(PLACES) as ZoneType[]).filter((t) => allZones.some((z) => z.type === t));

  return (
    <>
      <Hero
        eyebrow={`${greeting} · ${format.day(Date.now())}`}
        title={user?.display_name || user?.username || ""}
        status={!loaded ? { icon: LoaderCircle, text: tr("Loading"), ok: true } : fine ? { icon: CheckCircle2, text: tr("Everything is fine"), ok: true } : { icon: TriangleAlert, text: tr("Some things need your attention"), ok: false }}
        stats={[
          { label: msg("Devices online"), value: zones.data ? `${onlineNodes}/${allNodes.length}` : "–" },
          { label: msg("Active alerts"), value: alerts.data ? activeAlerts : "–", href: "/alerts" },
          { label: msg("Zones"), value: zones.data ? allZones.length : "–" },
        ]}
      />

      {(alerts.error !== null || activeAlerts > 0) && (
        <section className="mb-7">
          <GroupTitle
            icon={BellRing}
            tone="bg-danger-soft text-danger"
            title="Needs attention"
            count={alerts.data ? activeAlerts : undefined}
            action={
              <Link href="/alerts" className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary underline-offset-4 hover:underline">
                {tr("All alerts")}
                <ChevronRight className="size-4" />
              </Link>
            }
          />
          <Card>
            <Load of={alerts}>{(d) => <AlertList alerts={d.items} empty="No active alerts." onChange={alerts.reload} />}</Load>
          </Card>
        </section>
      )}

      {types.length > 1 && (
        <div role="group" aria-label={tr("Zones")} className="mb-6 flex flex-wrap gap-2">
          {(["all", ...types] as const).map((key) => {
            const place = key === "all" ? { label: msg("All"), icon: LayoutDashboard, tone: "bg-accent text-primary", border: "border-primary" } : PLACES[key];
            const active = filter === key;
            return (
              <button
                key={key}
                type="button"
                aria-pressed={active}
                onClick={() => setFilter(key)}
                className={cn(
                  "inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border-2 bg-card py-1 pr-4 pl-1.5 text-sm shadow-card transition-colors",
                  active ? `${place.border} font-bold text-foreground` : "border-transparent font-medium text-muted-foreground hover:text-foreground"
                )}
              >
                <span aria-hidden className={cn("grid size-8 place-items-center rounded-full", active ? place.tone : "bg-foreground/[0.06]")}>
                  <place.icon className="size-4" />
                </span>
                {tr(place.label)}
                <span className="text-xs font-semibold tabular-nums">{key === "all" ? allZones.length : allZones.filter((z) => z.type === key).length}</span>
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

          const show = (type: ZoneType) => filter === "all" || filter === type;
          const group = (type: ZoneType, cards: React.ReactNode[]) =>
            show(type) &&
            cards.length > 0 && (
              <section className="min-w-0">
                <GroupTitle icon={PLACES[type].icon} tone={PLACES[type].tone} title={PLACES[type].label} count={cards.length} />
                <div className={cn("grid items-start gap-4", cards.length > 1 && "xl:grid-cols-2")}>{cards}</div>
              </section>
            );
          // One house and one coop fit next to each other
          const pair = filter === "all" && houseCards.length === 1 && poultryCards.length === 1;

          return (
            <div className="grid gap-8">
              <div className={cn("grid items-start gap-8", pair && "gap-x-4 xl:grid-cols-2")}>
                {group("house", houseCards)}
                {group("poultry", poultryCards)}
              </div>
              {group("hydroponic", hydroCards)}
              {group("irrigation", irrigationCards)}
            </div>
          );
        }}
      </Load>
    </>
  );
}
