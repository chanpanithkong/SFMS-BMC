"use client";

import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { Card, PageHeader } from "@/components/ui";
import { ZoneCard } from "@/components/zone-cards";
import type { Zone } from "@/lib/types";

const PLACE = PLACES.hydroponic;

export default function HydroponicsListPage() {
  const { tr } = useAuth();
  const zones = useApi<Zone[]>("/zones?type=hydroponic", ["device.", "sensor.", "hydro."]);
  return (
    <>
      <PageHeader title={tr(PLACE.label)} subtitle={tr("Water, nutrients and pump of every tank.")} icon={PLACE.icon} tone={PLACE.tone} />
      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="grid gap-4 md:grid-cols-2 min-[1500px]:grid-cols-3">
              {list.map((z) => (
                <ZoneCard key={z.id} zone={z} />
              ))}
            </div>
          ) : (
            <Card>
              <Empty icon={PLACE.icon} text="No hydroponic zones yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
