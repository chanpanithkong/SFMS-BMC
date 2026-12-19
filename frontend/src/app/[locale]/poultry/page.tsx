"use client";

import { ArrowRight, Bird } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load, OnlineBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader } from "@/components/ui";
import { Link } from "@/i18n/routing";
import type { Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

export default function PoultryListPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones?type=poultry", ["device.", "sensor."]);

  return (
    <>
      <PageHeader
        title={tr("Poultry")}
        subtitle={tr("Read-only climate, brooder, exhaust fan, heat lamp and lighting status.")}
        icon={Bird}
      />

      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((z) => {
                const node = z.nodes[0];
                const r = node?.readings ?? {};
                const failsafes = node?.state.failsafes ?? [];
                return (
                  <Link key={z.id} href={`/poultry/${z.id}`} className="group block">
                    <Card className={`flex h-full flex-col justify-between transition-colors group-hover:border-amber-400 ${ZONE_THEMES.poultry.cardBg}`}>
                      <div className={`h-1.5 w-full ${ZONE_THEMES.poultry.stripe}`} />
                      <div className="flex flex-1 flex-col justify-between p-4">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h2 className="font-semibold group-hover:text-primary">{pick(z)}</h2>
                          {node && <OnlineBadge online={node.online} />}
                        </div>

                        <div className="mt-4 grid grid-cols-2 gap-2 text-sm tabular-nums">
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{tr("Air temperature")}</p>
                            <p className="font-semibold">{r.temperature?.quality === "fault" ? tr("Fault") : `${format.number(r.temperature?.value, 1)} °C`}</p>
                          </div>
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{tr("Humidity")}</p>
                            <p className="font-semibold">{r.humidity?.quality === "fault" ? tr("Fault") : `${format.number(r.humidity?.value, 0)} %`}</p>
                          </div>
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{tr("Brooder temperature")}</p>
                            <p className="font-semibold">{r.brooder_temp?.quality === "fault" ? tr("Fault") : `${format.number(r.brooder_temp?.value, 1)} °C`}</p>
                          </div>
                          <div className="rounded-lg bg-muted/60 p-2.5">
                            <p className="text-xs text-muted-foreground">{tr("Drinking water temperature")}</p>
                            <p className="font-semibold">{r.water_temp?.quality === "fault" ? tr("Fault") : `${format.number(r.water_temp?.value, 1)} °C`}</p>
                          </div>
                        </div>

                        {failsafes.length > 0 && (
                          <div className="mt-3">
                            <Badge tone="amber">{tr("Active safety rules")}: {failsafes.length}</Badge>
                          </div>
                        )}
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
              <Empty text="No poultry zones yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
