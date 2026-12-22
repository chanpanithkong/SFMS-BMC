"use client";

import { Sprout } from "lucide-react";
import { Empty, Load } from "@/components/common";
import { ZoneCard } from "@/components/hydro";
import { PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { PageHeader } from "@/components/ui";
import type { Zone } from "@/lib/types";

export default function HydroponicsPage() {
  const zones = useApi<Zone[]>("/zones?type=hydroponic", ["device.", "sensor.", "hydro."]);
  return (
    <>
      <PageHeader title="Hydroponics" subtitle="Each reservoir is one zone with its own device, targets and dosing." icon={Sprout} tone={PLACES.hydroponic.tone} />
      <Load of={zones}>
        {(all) =>
          all.length ? (
            <div className="grid gap-4 xl:grid-cols-2">{all.map((z) => z.hydro && <ZoneCard key={z.id} zone={z.hydro} />)}</div>
          ) : (
            <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />
          )
        }
      </Load>
    </>
  );
}
