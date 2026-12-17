"use client";

import { Egg, House as HouseIcon, PowerOff, TriangleAlert } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, OnlineBadge, useAction } from "@/components/common";
import { useLive } from "@/components/live";
import { OutputRow } from "@/components/outputs";
import { Badge, Button, Card, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { FAILSAFES, METRICS } from "@/lib/labels";
import type { Named, PoultryZone, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

/** All outputs of one house zone, with one button for all lamps and fans (FR-HOUSE-13). */
export function HouseZone({ zone, onChange }: { zone: Zone; onChange: () => void }) {
  const { tr, pick, can } = useAuth();
  const { connected, notify } = useLive();
  const { busy, run } = useAction();
  const outputs = zone.outputs ?? [];
  const simple = outputs.filter((o) => o.type !== "appliance");
  const allOff = async () => {
    await run(async () => {
      const { failed } = await api<{ failed: Named[] }>(`/zones/${zone.id}/all-off`, "POST");
      if (failed.length) notify(tr("These devices did not switch off: {names}", { names: failed.map((f) => pick(f)).join(", ") }), false);
      else notify(tr("All lamps and fans in {zone} are off.", { zone: pick(zone) }));
    });
    onChange();
  };
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3 sm:px-5">
        <h2 className="flex min-w-0 items-center gap-2 break-words text-base font-semibold">
          <HouseIcon className="size-4 shrink-0 text-primary" />
          {pick(zone)}
        </h2>
        {can("control") && simple.length > 0 && (
          <Button variant="outline" size="lg" disabled={busy || !connected} onClick={() => void allOff()}>
            <PowerOff className="size-4" />
            {tr("All lamps and fans off")}
          </Button>
        )}
      </div>
      {outputs.length ? (
        <ul className="divide-y divide-border">
          {outputs.map((o) => (
            <OutputRow key={o.id} output={o} onChange={onChange} />
          ))}
        </ul>
      ) : (
        <Empty text="Nothing to switch here yet. An admin can add lamps, fans and appliances under Devices." />
      )}
    </Card>
  );
}

export const COOP_METRICS = ["temperature", "humidity", "brooder_temp", "water_temp"] as const;
export type CoopMetric = (typeof COOP_METRICS)[number];
export const BROODER_CUT_OFF = 38; // fixed in the firmware (FR-POULTRY-09)

export function coopJudge(zone: PoultryZone, metric: CoopMetric): { text: string; tone: "emerald" | "amber" | "rose" | "slate" } {
  const reading = zone.node?.readings[metric];
  if (!zone.node || !reading) return { text: msg("No data"), tone: "slate" };
  if (!zone.node.online) return { text: msg("Old value"), tone: "slate" };
  if (reading.quality !== "good" || reading.value === null) return { text: msg("Sensor fault"), tone: "rose" };
  if (metric === "temperature" && reading.value > zone.settings.fan_on) return { text: msg("Too hot"), tone: "rose" };
  if (metric === "brooder_temp") {
    const target = zone.node.state.setpoint ?? zone.settings.lamp_setpoint;
    if (reading.value > BROODER_CUT_OFF) return { text: msg("Too hot"), tone: "rose" };
    if (reading.value < target - 2) return { text: msg("Below the target"), tone: "amber" };
    if (reading.value > target + 2) return { text: msg("Above the target"), tone: "amber" };
    return { text: msg("In range"), tone: "emerald" };
  }
  return { text: msg("OK"), tone: "emerald" };
}

/** The name an admin gave to the sensor, or the name of the measurement (FR-POULTRY-02). */
export function useSensorName(zone: PoultryZone) {
  const { tr, pick } = useAuth();
  return (metric: CoopMetric) => pick(zone.sensors.find((s) => s.type === metric)) || tr(METRICS[metric]);
}

export function CoopValue({ zone, metric, large }: { zone: PoultryZone; metric: CoopMetric; large?: boolean }) {
  const { tr } = useAuth();
  const format = useFormat();
  const name = useSensorName(zone);
  const reading = zone.node?.readings[metric];
  const { text, tone } = coopJudge(zone, metric);
  return (
    <div className="min-w-0">
      <p className="break-words text-xs text-muted-foreground">{name(metric)}</p>
      <p className={cn("font-semibold tabular-nums", large ? "text-2xl" : "text-lg", tone === "slate" && "text-muted-foreground")}>
        {format.number(reading?.value, metric === "humidity" ? 0 : 1)}
        <span className="ml-1 text-xs font-normal text-muted-foreground">{metric === "humidity" ? "%" : "°C"}</span>
      </p>
      <Badge tone={tone} className="mt-1 whitespace-normal">
        {tr(text)}
      </Badge>
    </div>
  );
}

/** Active fail-safes in words (FR-POULTRY-12). */
export function Failsafes({ zone }: { zone: PoultryZone }) {
  const { tr } = useAuth();
  const state = zone.node?.state;
  if (!zone.node?.online || !state) return null;
  const active = [...(state.failsafes ?? []), ...(state.time_valid === false ? ["no_time"] : [])];
  if (!active.length) return null;
  return (
    <ul className="space-y-2" aria-label={tr("Active safety rules")}>
      {active.map((f) => (
        <li key={f} className="flex gap-2 rounded-lg border border-warning/30 bg-warning-soft px-3 py-2 text-sm font-medium text-warning">
          <TriangleAlert className="mt-0.5 size-4 shrink-0" />
          {tr(FAILSAFES[f] ?? f)}
        </li>
      ))}
    </ul>
  );
}

export function CoopCard({ zone }: { zone: PoultryZone }) {
  const { tr, pick } = useAuth();
  return (
    <Card interactive className="h-full">
      <Link href={`/poultry/${zone.id}`} className="block h-full rounded-xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex min-w-0 items-center gap-2 break-words text-base font-semibold">
            <Egg className="size-4 shrink-0 text-primary" />
            {pick(zone)}
          </h3>
          {zone.node ? <OnlineBadge online={zone.node.online} /> : <Badge tone="slate">{tr("No device")}</Badge>}
        </div>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {COOP_METRICS.map((m) => (
            <CoopValue key={m} zone={zone} metric={m} />
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-border pt-3">
          {zone.outputs.map((o) => (
            <Badge key={o.id} tone={o.online && o.on ? "emerald" : "slate"} className="whitespace-normal">
              {`${pick(o)}: ${o.on === null || !o.online ? tr("Unknown") : o.on ? tr("On") : tr("Off")}`}
            </Badge>
          ))}
          {zone.node?.online && (zone.node.state.failsafes ?? []).length > 0 && (
            <Badge tone="amber">
              <TriangleAlert className="size-3" />
              {tr("Safety rule")}
            </Badge>
          )}
        </div>
      </Link>
    </Card>
  );
}
