"use client";

import { ArrowRight, Sprout } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load, OnlineBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader } from "@/components/ui";
import { Link } from "@/i18n/routing";
import { CIRCULATION } from "@/lib/labels";
import type { Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

export default function HydroponicsListPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones?type=hydroponic", ["device.", "sensor.", "hydro."]);

  return (
    <>
      <PageHeader
        title={tr("Hydroponics")}
        subtitle={tr("Read-only overview of all NFT lettuce reservoirs, probes, circulation and dosing.")}
        icon={Sprout}
      />

      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((z) => {
                const node = z.nodes[0];
                const r = node?.readings ?? {};
                const circ = node?.state.circulation;
                return (
                  <Link key={z.id} href={`/hydroponics/${z.id}`} className="group block">
                    <Card className={`flex h-full flex-col justify-between transition-colors group-hover:border-emerald-400 ${ZONE_THEMES.hydroponic.cardBg}`}>
                      <div className={`h-1.5 w-full ${ZONE_THEMES.hydroponic.stripe}`} />
                      <div className="flex flex-1 flex-col justify-between p-4">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h2 className="font-semibold group-hover:text-primary">{pick(z)}</h2>
                          {node && <OnlineBadge online={node.online} />}
                        </div>

                        <div className="mt-4 grid grid-cols-2 gap-2 text-sm tabular-nums">
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{"pH"}</p>
                            <p className="font-semibold">{r.ph?.quality === "fault" ? tr("Fault") : format.number(r.ph?.value, 2)}</p>
                          </div>
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{"EC"}</p>
                            <p className="font-semibold">{r.ec?.quality === "fault" ? tr("Fault") : `${format.number(r.ec?.value, 2)} mS/cm`}</p>
                          </div>
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{tr("Solution temperature")}</p>
                            <p className="font-semibold">{r.solution_temp?.quality === "fault" ? tr("Fault") : `${format.number(r.solution_temp?.value, 1)} °C`}</p>
                          </div>
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{tr("Tank level")}</p>
                            <p className="font-semibold">{r.level?.quality === "fault" ? tr("Fault") : `${format.number(r.level?.value, 0)} %`}</p>
                          </div>
                        </div>

                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {circ && (
                            <Badge tone={circ.on ? "emerald" : "amber"}>
                              {tr(CIRCULATION[circ.state] ?? circ.state)}
                            </Badge>
                          )}
                          {node?.state.tank === "low" && <Badge tone="red">{tr("Tank water low")}</Badge>}
                          {node?.state.supply && !node.state.supply.mains && <Badge tone="amber">{tr("Backup power")}</Badge>}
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
              <Empty text="No hydroponic zones yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
