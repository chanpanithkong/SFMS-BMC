"use client";

import { Droplets } from "lucide-react";
import { Empty, Load } from "@/components/common";
import { GardenCard } from "@/components/irrigation";
import { PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { cn, PageHeader } from "@/components/ui";
import type { Zone } from "@/lib/types";

export default function IrrigationPage() {
  const zones = useApi<Zone[]>("/zones?type=irrigation", ["device.", "sensor.", "irrigation."]);
  return (
    <>
      <PageHeader title="Irrigation" subtitle="Soil moisture and watering of each bed. The device waters by its own rules without the server." icon={Droplets} tone={PLACES.irrigation.tone} />
      <Load of={zones}>
        {(all) =>
          all.length ? (
            <div className={cn("grid items-start gap-4", all.length > 1 && "xl:grid-cols-2")}>{all.map((z) => z.irrigation && <GardenCard key={z.id} zone={z.irrigation} onChange={zones.reload} />)}</div>
          ) : (
            <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />
          )
        }
      </Load>
    </>
  );
}
