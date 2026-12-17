"use client";

import { House } from "lucide-react";
import { Empty, Load } from "@/components/common";
import { HouseZone } from "@/components/farm";
import { useApi } from "@/components/live";
import { PageHeader } from "@/components/ui";
import type { Zone } from "@/lib/types";

export default function HousePage() {
  const zones = useApi<Zone[]>("/zones?type=house", ["device."]);
  return (
    <>
      <PageHeader title="House" subtitle="Lamps, fans and strong appliances. The state shown is the one that the device reported." icon={House} />
      <Load of={zones}>
        {(all) =>
          all.length ? (
            <div className="grid items-start gap-5 xl:grid-cols-2">
              {all.map((z) => (
                <HouseZone key={z.id} zone={z} onChange={zones.reload} />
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
