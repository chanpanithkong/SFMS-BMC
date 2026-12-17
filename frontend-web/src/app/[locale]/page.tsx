"use client";

import { LayoutDashboard } from "lucide-react";
import { AlertList } from "@/components/alert-list";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { ZoneCard } from "@/components/hydro";
import { useApi } from "@/components/live";
import { PageHeader, Section } from "@/components/ui";
import { Link } from "@/i18n/routing";
import type { Alert, Paged, Zone } from "@/lib/types";

export default function DashboardPage() {
  const { tr } = useAuth();
  const zones = useApi<Zone[]>("/zones", ["device.", "sensor.", "hydro."]);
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
      <h2 className="mb-3 text-base font-semibold">{tr("Hydroponic zones")}</h2>
      <Load of={zones}>
        {(all) => {
          const hydro = all.flatMap((z) => (z.hydro ? [z.hydro] : []));
          return hydro.length ? (
            <div className="grid gap-4 xl:grid-cols-2">
              {hydro.map((z) => (
                <ZoneCard key={z.id} zone={z} />
              ))}
            </div>
          ) : (
            <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />
          );
        }}
      </Load>
    </>
  );
}
