"use client";

import { House } from "lucide-react";
import { ZoneCameras } from "@/components/cameras";
import { Empty, Load } from "@/components/common";
import { HouseZone } from "@/components/farm";
import { PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { cn, PageHeader } from "@/components/ui";
import type { Zone } from "@/lib/types";

export default function HousePage() {
  const zones = useApi<Zone[]>("/zones?type=house", ["device."]);
  return (
    <>
      <PageHeader title="House" subtitle="Lamps, fans and strong appliances. The state shown is the one that the device reported." icon={House} tone={PLACES.house.tone} />
      <Load of={zones}>
        {(all) =>
          all.length ? (
            <div className={cn("grid items-start gap-5", all.length > 1 && "xl:grid-cols-2")}>
              {all.map((z) => (
                <div key={z.id} className="space-y-4">
                  <HouseZone zone={z} onChange={zones.reload} />
                  <ZoneCameras zoneId={z.id} />
                </div>
              ))}
            </div>
          ) : (
            <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />
          )
        }
      </Load>
    </>
  );
}
