"use client";

import { Egg } from "lucide-react";
import { Empty, Load } from "@/components/common";
import { CoopCard } from "@/components/farm";
import { PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { PageHeader } from "@/components/ui";
import type { Zone } from "@/lib/types";

export default function PoultryPage() {
  const zones = useApi<Zone[]>("/zones?type=poultry", ["device.", "sensor."]);
  return (
    <>
      <PageHeader title="Poultry" subtitle="Climate, heat lamp and lighting of each coop. The device keeps the birds safe without the server." icon={Egg} tone={PLACES.poultry.tone} />
      <Load of={zones}>
        {(all) =>
          all.length ? (
            <div className="grid gap-4 xl:grid-cols-2">{all.map((z) => z.poultry && <CoopCard key={z.id} zone={z.poultry} />)}</div>
          ) : (
            <Empty text="There are no zones yet. An admin can add them under Zones and Devices." />
          )
        }
      </Load>
    </>
  );
}
