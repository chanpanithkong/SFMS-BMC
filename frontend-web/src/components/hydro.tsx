"use client";

import { AlertTriangle, Battery, BatteryLow, BatteryWarning, Plug } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { OnlineBadge, useCountdown } from "@/components/common";
import { Badge, Card, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { CIRCULATION, METRICS } from "@/lib/labels";
import type { HydroZone, NodeState } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export const METRIC_KEYS = ["ph", "ec", "solution_temp", "level"] as const;
export type MetricKey = (typeof METRIC_KEYS)[number];
export const DIGITS: Record<MetricKey, number> = { ph: 2, ec: 2, solution_temp: 1, level: 0 };

type Tone = "emerald" | "amber" | "rose" | "slate";

/** Judge a live value against the zone's own limits, in words as well as colour. */
export function judge(zone: HydroZone, metric: MetricKey): { text: string; tone: Tone } {
  const s = zone.settings;
  const reading = zone.node?.readings[metric];
  if (!zone.node || !reading) return { text: msg("No data"), tone: "slate" };
  if (!zone.node.online) return { text: msg("Old value"), tone: "slate" };
  if (reading.quality !== "good" || reading.value === null) return { text: msg("Sensor fault"), tone: "amber" };
  const v = reading.value;
  if (metric === "ph" || metric === "ec") {
    const [low, high] = metric === "ph" ? [s.ph_min, s.ph_max] : [s.ec_min, s.ec_max];
    if (v < low) return { text: msg("Too low"), tone: "amber" };
    return v > high ? { text: msg("Too high"), tone: "amber" } : { text: msg("In range"), tone: "emerald" };
  }
  if (metric === "solution_temp") {
    if (v > s.temp_critical) return { text: msg("Too hot"), tone: "rose" };
    return v > s.temp_warning ? { text: msg("Warm"), tone: "amber" } : { text: msg("In range"), tone: "emerald" };
  }
  return zone.node.state.tank === "low" ? { text: msg("Too low"), tone: "rose" } : { text: msg("OK"), tone: "emerald" };
}

export function MetricValue({ zone, metric, large }: { zone: HydroZone; metric: MetricKey; large?: boolean }) {
  const { tr } = useAuth();
  const format = useFormat();
  const reading = zone.node?.readings[metric];
  const { text, tone } = judge(zone, metric);
  return (
    <div className="min-w-0">
      <p className="text-xs text-muted-foreground">{tr(METRICS[metric])}</p>
      <p className={cn("font-semibold tabular-nums", large ? "text-2xl" : "text-lg", tone === "slate" && "text-muted-foreground")}>
        {format.number(reading?.value, DIGITS[metric])}
        {metric !== "ph" && <span className="ml-1 text-xs font-normal text-muted-foreground">{reading?.unit}</span>}
      </p>
      <Badge tone={tone} className="mt-1 whitespace-normal">
        {tr(text)}
      </Badge>
    </div>
  );
}

export function CirculationBadge({ zone }: { zone: HydroZone }) {
  const { tr } = useAuth();
  const format = useFormat();
  const state = zone.node?.state;
  const c = state?.circulation;
  const left = useCountdown(c?.remaining_sec, state?.ts);
  if (!zone.node?.online || !c) return <Badge tone="slate">{tr("Pump state unknown")}</Badge>;
  const bad = c.state === "tank_low" || state?.flow_fault;
  return (
    <Badge tone={bad ? "rose" : c.on ? "emerald" : c.state === "off_interval" ? "slate" : "amber"} className="whitespace-normal">
      {state?.flow_fault ? tr("Pump on without flow") : tr(CIRCULATION[c.state] ?? c.state)}
      {left > 0 && ` · ${format.duration(left)}`}
    </Badge>
  );
}

export function SupplyBadge({ supply }: { supply: NodeState["supply"] }) {
  const { tr } = useAuth();
  if (!supply) return null;
  return (
    <>
      <Badge tone={supply.mains ? "emerald" : "amber"}>
        {supply.mains ? <Plug className="size-3" /> : <Battery className="size-3" />}
        {supply.mains ? tr("Mains power") : tr("Running on battery")}
      </Badge>
      {supply.battery !== "ok" && (
        <Badge tone="rose">
          {supply.battery === "low" ? <BatteryLow className="size-3" /> : <BatteryWarning className="size-3" />}
          {supply.battery === "low" ? tr("Battery low") : tr("Battery disconnected")}
        </Badge>
      )}
    </>
  );
}

export function ZoneCard({ zone }: { zone: HydroZone }) {
  const { tr, pick } = useAuth();
  const due = Object.values(zone.calibration).some((c) => c?.due);
  return (
    <Card interactive className="h-full">
      <Link href={`/hydroponics/${zone.id}`} className="block h-full rounded-xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="min-w-0 break-words text-base font-semibold">{pick(zone)}</h3>
          {zone.node ? <OnlineBadge online={zone.node.online} /> : <Badge tone="slate">{tr("No device")}</Badge>}
        </div>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {METRIC_KEYS.map((m) => (
            <MetricValue key={m} zone={zone} metric={m} />
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-border pt-3">
          <CirculationBadge zone={zone} />
          {zone.node?.online && <SupplyBadge supply={zone.node.state.supply} />}
          {zone.node && due && (
            <Badge tone="amber">
              <AlertTriangle className="size-3" />
              {tr("Calibration due")}
            </Badge>
          )}
        </div>
      </Link>
    </Card>
  );
}
