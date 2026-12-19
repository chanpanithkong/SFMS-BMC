"use client";

import { Clock, Home, Power, PowerOff, Zap } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart } from "@/components/charts";
import { Empty, Load, OnlineBadge } from "@/components/common";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, PageHeader, Section, cn } from "@/components/ui";
import { api } from "@/lib/api";
import { OUTPUT_TYPES, SOURCES } from "@/lib/labels";
import type { Output, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

export default function HousePage() {
  const { tr, pick, can, errorText } = useAuth();
  const { connected, notify } = useLive();
  const format = useFormat();
  const zones = useApi<Zone[]>("/zones?type=house", ["device."]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmOutput, setConfirmOutput] = useState<Output | null>(null);

  const canControl = can("control");
  const theme = ZONE_THEMES.house;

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
        icon={Home}
      />

      <Load of={zones}>
        {(list) =>
          list.length ? (
            <div className="space-y-5">
              <div className="grid gap-4 lg:grid-cols-2">
                <BarMetricChart
                  title="Outputs currently on"
                  data={list.map((z) => {
                    const total = z.outputs?.length ?? 0;
                    const onCount = (z.outputs ?? []).filter((o) => o.on).length;
                    return { label: pick(z), value: onCount, color: "#4f46e5", detail: `${onCount} / ${total}` };
                  })}
                />
                <BarMetricChart
                  title="Output status"
                  data={list.flatMap((z) => z.outputs ?? []).map((o) => ({
                    label: pick(o),
                    value: o.on ? (o.remaining_sec ? Math.ceil(o.remaining_sec / 60) : 1) : 0,
                    color: o.on ? (o.safety_class === "high_power" ? "#f59e0b" : "#10b981") : "#cbd5e1",
                    detail: !o.online
                      ? tr("Offline")
                      : o.on
                      ? o.remaining_sec
                        ? `${tr("ON")} · ${format.duration(o.remaining_sec)}`
                        : tr("ON")
                      : tr("OFF"),
                  }))}
                />
              </div>
              {list.map((zone) => (
                <Section
                  key={zone.id}
                  title={pick(zone)}
                  className={theme.cardBg}
                  actions={
                    <div className="flex items-center gap-2">
                      {canControl && zone.outputs?.some((o) => o.on && o.type !== "appliance") && (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={!connected || busyId === zone.id}
                          onClick={() => void allOff(zone.id)}
                        >
                          <PowerOff className="size-3.5" />
                          {tr("All off")}
                        </Button>
                      )}
                      {zone.nodes[0] && <OnlineBadge online={zone.nodes[0].online} />}
                    </div>
                  }
                >
                  {zone.outputs?.length ? (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {zone.outputs.map((o) => {
                        const isHigh = o.safety_class === "high_power" || o.type === "appliance";
                        const disabled = !connected || !o.online || o.maintenance || busyId === o.id;
                        return (
                          <Card key={o.id} className={cn("p-4", o.on ? "border-emerald-300 bg-white" : "bg-white/95")}>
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

                            {canControl && (
                              <div className="mt-3 flex gap-2">
                                {o.on ? (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    className="w-full"
                                    disabled={disabled}
                                    onClick={() => void sendCommand(o, "off")}
                                  >
                                    <PowerOff className="size-3.5" />
                                    {tr("Turn off")}
                                  </Button>
                                ) : (
                                  <Button
                                    variant="primary"
                                    size="sm"
                                    className="w-full"
                                    disabled={disabled}
                                    onClick={() => (isHigh ? setConfirmOutput(o) : void sendCommand(o, "on"))}
                                  >
                                    <Power className="size-3.5" />
                                    {tr("Turn on")}
                                  </Button>
                                )}
                              </div>
                            )}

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
            <Card className={theme.cardBg}>
              <Empty text="No house zones yet." />
            </Card>
          )
        }
      </Load>

      {/* High-power appliance confirmation dialog (FR-HOUSE-08) */}
      {confirmOutput && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4 backdrop-blur-xs">
          <Card className="w-full max-w-sm p-5 shadow-xl">
            <h2 className="text-base font-semibold text-zinc-950">{tr("Confirm high-power appliance")}</h2>
            <p className="mt-2 text-sm text-zinc-600">
              {tr("Turn on {name}? It will stop automatically after {duration}.", {
                name: pick(confirmOutput),
                duration: format.duration(confirmOutput.max_runtime_sec ?? 3600),
              })}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setConfirmOutput(null)}>
                {tr("Cancel")}
              </Button>
              <Button
                disabled={busyId === confirmOutput.id}
                onClick={() => void sendCommand(confirmOutput, "on", true)}
              >
                <Zap className="size-4" />
                {tr("Turn on")}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </>
  );
}
