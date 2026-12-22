"use client";

import { Clock, Power, PowerOff, TriangleAlert, Zap } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Dialog, Empty, Load, OnlineBadge } from "@/components/common";
import { Bubble, PLACES, Switch } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, PageHeader, cn } from "@/components/ui";
import { OUTPUT_ICONS } from "@/components/zone-cards";
import { api } from "@/lib/api";
import { SOURCES } from "@/lib/labels";
import type { Output, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export default function HousePage() {
  const { tr, pick, can, errorText } = useAuth();
  const { connected, notify } = useLive();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones?type=house", ["device."]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmOutput, setConfirmOutput] = useState<Output | null>(null);

  const canControl = can("control");

  const sendCommand = async (o: Output, action: "on" | "off", withToken = false) => {
    setBusyId(o.id);
    try {
      let token: string | undefined;
      if (withToken) {
        const res = await api<{ token: string }>(`/devices/${o.id}/confirm`, "POST");
        token = res.token;
      }
      await api(`/devices/${o.id}/commands`, "POST", { action, ...(token ? { token } : {}) });
      notify(tr("Command confirmed."));
      void zones.reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
      setConfirmOutput(null);
    }
  };

  const allOff = async (zoneId: string) => {
    setBusyId(zoneId);
    try {
      await api(`/zones/${zoneId}/all-off`, "POST");
      notify(tr("All lamps and fans switched off."));
      void zones.reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <PageHeader
        title={tr("House")}
        subtitle={tr(canControl ? "Control and monitor lamps, fans and high-power appliances." : "Read-only status of lamps, fans and high-power appliances.")}
        icon={PLACES.house.icon}
        tone={PLACES.house.tone}
      />

      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="space-y-5">
              {list.map((zone) => {
                const outputs = zone.outputs ?? [];
                const onCount = outputs.filter((o) => o.on && o.online).length;
                return (
                  <Card key={zone.id} className="p-4 sm:p-5">
                    <div className="mb-4 flex flex-wrap items-center gap-3">
                      <Bubble icon={PLACES.house.icon} tone={PLACES.house.tone} />
                      <div className="min-w-[8rem] flex-1">
                        <h2 className="break-words text-lg font-bold">{pick(zone)}</h2>
                        <p className="text-sm text-muted-foreground">{tr("{on} of {total} outputs on", { on: onCount, total: outputs.length })}</p>
                      </div>
                      {zone.nodes[0] && <OnlineBadge online={zone.nodes[0].online} />}
                      {canControl && outputs.some((o) => o.on && o.type !== "appliance") && (
                        <Button variant="soft" disabled={!connected || busyId === zone.id} onClick={() => void allOff(zone.id)}>
                          <PowerOff className="size-4" />
                          {tr("All off")}
                        </Button>
                      )}
                    </div>
                    {outputs.length ? (
                      <ul className="grid grid-cols-[repeat(auto-fill,minmax(9rem,1fr))] gap-3 sm:grid-cols-[repeat(auto-fill,minmax(230px,1fr))]">
                        {outputs.map((o) => {
                          const isHigh = o.safety_class === "high_power" || o.type === "appliance";
                          const on = o.online && !!o.on;
                          const Icon = OUTPUT_ICONS[o.type] ?? Power;
                          return (
                            <li key={o.id} className={cn("flex min-w-0 flex-col rounded-xl border p-4 transition-colors", on ? "border-house/50 bg-house/[0.1]" : "border-border/70 bg-foreground/[0.02]")}>
                              <div className="flex items-start justify-between gap-2">
                                <Bubble icon={Icon} tone={on ? "bg-house text-white" : "bg-foreground/[0.07] text-muted-foreground"} />
                                {canControl && (
                                  <Switch
                                    on={on}
                                    label={pick(o)}
                                    tone="bg-house"
                                    busy={busyId === o.id}
                                    disabled={!connected || !o.online || o.maintenance || busyId === o.id}
                                    onChange={() => (o.on ? void sendCommand(o, "off") : isHigh ? setConfirmOutput(o) : void sendCommand(o, "on"))}
                                  />
                                )}
                              </div>
                              <p className="mt-3 break-words text-base font-bold">{pick(o)}</p>
                              <p className={cn("text-sm", on ? "font-semibold text-house" : "text-muted-foreground")}>{!o.online ? tr("Offline") : on ? tr("On") : tr("Off")}</p>
                              <div className="mt-2 flex flex-wrap gap-1.5">
                                {isHigh && (
                                  <Badge tone="amber">
                                    <Zap className="size-3" aria-hidden />
                                    {tr("High power")}
                                    {o.max_runtime_sec ? ` · ${tr("Max")} ${format.duration(o.max_runtime_sec)}` : ""}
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
                              <p className="mt-auto pt-3 text-xs text-muted-foreground">
                                {o.source ? tr(SOURCES[o.source] ?? o.source) : "–"}
                                <span className="block tabular-nums">{format.seconds(o.state_ts)}</span>
                              </p>
                            </li>
                          );
                        })}
                      </ul>
                    ) : (
                      <Empty text="No outputs configured in this zone." />
                    )}
                  </Card>
                );
              })}
            </div>
          ) : (
            <Card>
              <Empty icon={PLACES.house.icon} text="No house zones yet." />
            </Card>
          )
        }
      </Load>

      {/* High-power appliance confirmation dialog (FR-HOUSE-08) */}
      {confirmOutput && (
        <Dialog title={tr("Confirm high-power appliance")} onClose={() => setConfirmOutput(null)}>
          <p className="mt-3 text-sm">
            {tr("Turn on {name}? It will stop automatically after {duration}.", {
              name: pick(confirmOutput),
              duration: format.duration(confirmOutput.max_runtime_sec ?? 3600),
            })}
          </p>
          <p className="mt-4 flex gap-2.5 rounded-lg bg-warning-soft p-3.5 text-sm font-medium text-warning">
            <TriangleAlert className="size-5 shrink-0" aria-hidden />
            {tr("Make sure that the appliance is ready and that nothing near it can burn.")}
          </p>
          <div className="mt-6 flex justify-end gap-2">
            <Button variant="outline" onClick={() => setConfirmOutput(null)}>
              {tr("Cancel")}
            </Button>
            <Button variant="danger" disabled={busyId === confirmOutput.id} onClick={() => void sendCommand(confirmOutput, "on", true)}>
              <Zap className="size-4" />
              {tr("Turn on")}
            </Button>
          </div>
        </Dialog>
      )}
    </>
  );
}
