"use client";

import { Clock, Home, Power, Zap } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load, OnlineBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader, Section } from "@/components/ui";
import { OUTPUT_TYPES, SOURCES } from "@/lib/labels";
import type { Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export default function HousePage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones?type=house", ["device."]);

  return (
    <>
      <PageHeader
        title={tr("House")}
        subtitle={tr("Read-only status of lamps, fans and high-power appliances.")}
        icon={Home}
      />

      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="space-y-5">
              {list.map((zone) => (
                <Section
                  key={zone.id}
                  title={pick(zone)}
                  actions={zone.nodes[0] && <OnlineBadge online={zone.nodes[0].online} />}
                >
                  {zone.outputs?.length ? (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {zone.outputs.map((o) => {
                        const isHigh = o.safety_class === "high_power" || o.type === "appliance";
                        return (
                          <Card key={o.id} className="p-4">
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <p className="font-semibold">{pick(o)}</p>
                                <p className="text-xs text-muted-foreground">
                                  {tr(OUTPUT_TYPES[o.type] ?? o.type)}
                                  {isHigh && o.max_runtime_sec ? ` · ${tr("Max")} ${format.duration(o.max_runtime_sec)}` : ""}
                                </p>
                              </div>
                              <Badge tone={!o.online ? "neutral" : o.on ? "emerald" : "neutral"}>
                                <Power className="size-3" aria-hidden />
                                {!o.online ? tr("Offline") : o.on ? tr("ON") : tr("OFF")}
                              </Badge>
                            </div>

                            <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
                              {isHigh && (
                                <Badge tone="amber">
                                  <Zap className="size-3" aria-hidden />
                                  {tr("High power")}
                                </Badge>
                              )}
                              {o.remaining_sec !== null && o.remaining_sec > 0 && (
                                <Badge tone="blue">
                                  <Clock className="size-3" aria-hidden />
                                  {format.duration(o.remaining_sec)}
                                </Badge>
                              )}
                              {o.cutoff && <Badge tone="red">{tr("Stopped at max runtime")}</Badge>}
                              {o.maintenance && <Badge tone="amber">{tr("Maintenance mode")}</Badge>}
                            </div>

                            <div className="mt-3 flex items-center justify-between border-t border-border pt-2.5 text-xs text-muted-foreground">
                              <span>{o.source ? tr(SOURCES[o.source] ?? o.source) : "–"}</span>
                              <span className="tabular-nums">{format.seconds(o.state_ts)}</span>
                            </div>
                          </Card>
                        );
                      })}
                    </div>
                  ) : (
                    <Empty text="No outputs configured in this zone." />
                  )}
                </Section>
              ))}
            </div>
          ) : (
            <Card>
              <Empty text="No house zones yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
