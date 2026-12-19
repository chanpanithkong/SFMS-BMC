"use client";

import { ArrowRight, Droplets } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load, OnlineBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader } from "@/components/ui";
import { Link } from "@/i18n/routing";
import type { Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

export default function IrrigationListPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones?type=irrigation", ["device.", "sensor.", "irrigation."]);

  return (
    <>
      <PageHeader
        title={tr("Irrigation")}
        subtitle={tr("Read-only status of soil irrigation gardens, beds, valves and moisture probes.")}
        icon={Droplets}
      />

      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((z) => {
                const node = z.nodes[0];
                const irr = z.irrigation;
                const activeBeds = irr?.beds.filter((b) => b.valve_on).length ?? 0;
                return (
                  <Link key={z.id} href={`/irrigation/${z.id}`} className="group block">
                    <Card className={`flex h-full flex-col justify-between transition-colors group-hover:border-sky-400 ${ZONE_THEMES.irrigation.cardBg}`}>
                      <div className={`h-1.5 w-full ${ZONE_THEMES.irrigation.stripe}`} />
                      <div className="flex flex-1 flex-col justify-between p-4">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h2 className="font-semibold group-hover:text-primary">{pick(z)}</h2>
                          {node && <OnlineBadge online={node.online} />}
                        </div>

                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {irr && <Badge>{tr("{count} beds", { count: irr.beds.length })}</Badge>}
                          {activeBeds > 0 && <Badge tone="emerald">{tr("Watering")}: {activeBeds}</Badge>}
                          {irr?.status.tank === "low" && <Badge tone="red">{tr("Tank water low")}</Badge>}
                          {irr?.status.leak && <Badge tone="red">{tr("Water leak")}</Badge>}
                          {irr?.status.rain && <Badge tone="blue">{tr("Rain")}</Badge>}
                        </div>
                      </div>

                      <div className="mt-4 flex items-center justify-between border-t border-black/10 pt-3 text-xs text-muted-foreground">
                        <span className="tabular-nums">{node ? format.seconds(node.last_seen_at) : tr("No device")}</span>
                        <span className="inline-flex items-center gap-1 font-medium text-primary">
                          {tr("Details")}
                          <ArrowRight className="size-3.5" />
                        </span>
                      </div>
                      </div>
                    </Card>
                  </Link>
                );
              })}
            </div>
          ) : (
            <Card>
              <Empty text="No irrigation zones yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
