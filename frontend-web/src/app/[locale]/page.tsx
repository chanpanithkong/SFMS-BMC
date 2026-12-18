"use client";

import { LayoutDashboard } from "lucide-react";
import React from "react";
import { AlertList } from "@/components/alert-list";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { CoopCard, HouseZone } from "@/components/farm";
import { ZoneCard } from "@/components/hydro";
import { GardenCard } from "@/components/irrigation";
import { useApi } from "@/components/live";
import { PageHeader, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import type { Alert, Paged, Zone } from "@/lib/types";

export default function DashboardPage() {
  const { tr } = useAuth();
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro.", "irrigation."]);
  const alerts = useApi<Paged<Alert>>("/alerts?page_size=5", ["alert."]);
  return (
    <>
      <PageHeader title="Dashboard" subtitle="The current state of all zones and the alerts that need attention." icon={LayoutDashboard} />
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
      <Load of={zones}>
        {(all) => {
          if (!all.length) return <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />;
          const group = (title: string, cards: React.ReactNode[]) =>
            cards.length > 0 && (
              <section className="mb-6">
                <h2 className="mb-3 text-base font-semibold">{tr(title)}</h2>
                <div className="grid items-start gap-4 xl:grid-cols-2">{cards}</div>
              </section>
            );
          return (
            <>
              {group(msg("House"), all.filter((z) => z.type === "house").map((z) => <HouseZone key={z.id} zone={z} onChange={zones.reload} />))}
              {group(msg("Poultry"), all.flatMap((z) => (z.poultry ? [<CoopCard key={z.id} zone={z.poultry} />] : [])))}
              {group(msg("Hydroponic zones"), all.flatMap((z) => (z.hydro ? [<ZoneCard key={z.id} zone={z.hydro} />] : [])))}
              {group(msg("Irrigation"), all.flatMap((z) => (z.irrigation ? [<GardenCard key={z.id} zone={z.irrigation} onChange={zones.reload} />] : [])))}
            </>
          );
        }}
      </Load>
    </>
  );
}
