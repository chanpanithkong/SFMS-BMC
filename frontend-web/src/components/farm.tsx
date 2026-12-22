"use client";

import { ChevronRight, CupSoda, Droplet, Egg, Heater, House as HouseIcon, PowerOff, Thermometer, TriangleAlert } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, OnlineBadge, useAction } from "@/components/common";
import { Bubble, PLACES } from "@/components/kit";
import { useLive } from "@/components/live";
import { OutputTile } from "@/components/outputs";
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
  const on = outputs.filter((o) => o.on && o.online).length;
  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 sm:p-5">
        <div className="flex min-w-0 items-center gap-3.5">
          <Bubble icon={HouseIcon} tone={PLACES.house.tone} />
          <div className="min-w-0">
            <h3 className="break-words text-base font-bold">{pick(zone)}</h3>
            <p className="text-sm text-muted-foreground">{on ? tr("Switched on: {n}", { n: on }) : tr("Everything is off")}</p>
          </div>
        </div>
        {can("control") && simple.length > 0 && (
          <Button variant="soft" size="lg" disabled={busy || !connected} onClick={() => void allOff()}>
            <PowerOff className="size-4" />
            {tr("All lamps and fans off")}
          </Button>
        )}
      </div>
      {outputs.length ? (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(130px,1fr))] gap-3 px-4 pb-4 sm:grid-cols-[repeat(auto-fill,minmax(190px,1fr))] sm:px-5 sm:pb-5">
          {outputs.map((o) => (
            <OutputTile key={o.id} output={o} onChange={onChange} />
          ))}
        </ul>
      ) : (
        <Empty text="Nothing to switch here yet. An admin can add lamps, fans and appliances under Devices." />
      )}
    </Card>
  );
}

export const COOP_METRICS = ["temperature", "humidity", "brooder_temp", "water_temp"] as const;
const METRIC_ICONS = { temperature: Thermometer, humidity: Droplet, brooder_temp: Heater, water_temp: CupSoda } as const;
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
  const Icon = METRIC_ICONS[metric];
  const reading = zone.node?.readings[metric];
  const { text, tone } = coopJudge(zone, metric);
  return (
    <div className="flex h-full min-w-0 flex-col rounded-lg bg-foreground/[0.035] p-3">
      <p className="flex items-start gap-1.5 text-xs font-medium text-muted-foreground">
        <Icon aria-hidden className="mt-px size-4 shrink-0 text-poultry" />
        <span className="min-w-0 break-words">{name(metric)}</span>
      </p>
      <p className={cn("mt-1 font-bold tabular-nums", large ? "text-3xl" : "text-xl", tone === "slate" && "text-muted-foreground")}>
        {format.number(reading?.value, metric === "humidity" ? 0 : 1)}
        <span className="ml-1 text-sm font-medium text-muted-foreground">{metric === "humidity" ? "%" : "°C"}</span>
      </p>
      <div className="mt-auto pt-2">
        <Badge tone={tone} className="whitespace-normal">
          {tr(text)}
        </Badge>
      </div>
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
        <li key={f} className="flex gap-2.5 rounded-xl border border-warning/25 bg-warning-soft px-4 py-3 text-sm font-semibold text-warning">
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
      <Link href={`/poultry/${zone.id}`} className="block h-full rounded-xl p-4 sm:p-5">
        <div className="flex items-center gap-3.5">
          <Bubble icon={Egg} tone={PLACES.poultry.tone} />
          <h3 className="min-w-0 flex-1 break-words text-base font-bold">{pick(zone)}</h3>
          {zone.node ? <OnlineBadge online={zone.node.online} /> : <Badge tone="slate">{tr("No device")}</Badge>}
          <ChevronRight aria-hidden className="-ml-1.5 size-5 shrink-0 text-muted-foreground" />
        </div>
        <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4 xl:grid-cols-2">
          {COOP_METRICS.map((m) => (
            <CoopValue key={m} zone={zone} metric={m} />
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5">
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
