"use client";

import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { Card, PageHeader } from "@/components/ui";
import { ZoneCard } from "@/components/zone-cards";
import type { Zone } from "@/lib/types";

const PLACE = PLACES.irrigation;

export default function IrrigationListPage() {
  const { tr } = useAuth();
  const zones = useApi<Zone[]>("/zones?type=irrigation", ["device.", "sensor.", "irrigation."]);
  return (
    <>
      <PageHeader title={tr(PLACE.label)} subtitle={tr("Soil and watering of every garden.")} icon={PLACE.icon} tone={PLACE.tone} />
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
              <Empty icon={PLACE.icon} text="No irrigation zones yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
