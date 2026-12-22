"use client";

import { AlertTriangle, Battery, BatteryLow, BatteryWarning, ChevronRight, Plug, Sprout } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { OnlineBadge, useCountdown } from "@/components/common";
import { Bubble, PLACES, RangeBar, Tank } from "@/components/kit";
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

/** The scale of a range bar: the good range of the zone with room on both sides. */
function scaleOf(zone: HydroZone, metric: MetricKey) {
  const s = zone.settings;
  if (metric === "solution_temp") return { low: 15, high: s.temp_warning, from: 15, to: s.temp_critical + 4 };
  const [low, high] = metric === "ph" ? [s.ph_min, s.ph_max] : [s.ec_min, s.ec_max];
  const room = Math.max(high - low, 0.2);
  return { low, high, from: Math.max(0, low - room), to: high + room };
}

/** One value with its judgement in words and, except for the tank, its place on the scale. */
export function MetricValue({ zone, metric, large }: { zone: HydroZone; metric: MetricKey; large?: boolean }) {
  const { tr } = useAuth();
  const format = useFormat();
  const reading = zone.node?.readings[metric];
  const { text, tone } = judge(zone, metric);
  const known = zone.node?.online && reading?.quality === "good" ? reading.value : null;
  const badge = (
    <Badge tone={tone} className="whitespace-normal">
      {tr(text)}
    </Badge>
  );
  const number = (
    <span className={cn("font-bold tabular-nums", large ? "text-3xl" : "text-lg", tone === "slate" && "text-muted-foreground")}>
      {format.number(reading?.value, DIGITS[metric])}
      {metric !== "ph" && <span className="ml-1 text-sm font-medium text-muted-foreground">{reading?.unit}</span>}
    </span>
  );
  if (large)
    return (
      <div className="min-w-0">
        <p className="text-sm font-medium text-muted-foreground">{tr(METRICS[metric])}</p>
        <p className="mt-1">{number}</p>
        <div className="mt-2">{badge}</div>
        {metric !== "level" && (
          <div className="mt-4">
            <RangeBar value={known} tone={tone} {...scaleOf(zone, metric)} />
          </div>
        )}
      </div>
    );
  return (
    <div className="min-w-0">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <p className="flex min-w-0 flex-wrap items-baseline gap-x-2">
          <span className="text-xs font-medium text-muted-foreground">{tr(METRICS[metric])}</span>
          {number}
        </p>
        {badge}
      </div>
      <RangeBar value={known} tone={tone} {...scaleOf(zone, metric)} />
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
  const format = useFormat();
  const level = zone.node?.readings.level;
  const tank = judge(zone, "level");
  const due = Object.values(zone.calibration).some((c) => c?.due);
  return (
    <Card interactive className="h-full">
      <Link href={`/hydroponics/${zone.id}`} className="block h-full rounded-xl p-4 sm:p-5">
        <div className="flex items-center gap-3.5">
          <Bubble icon={Sprout} tone={PLACES.hydroponic.tone} />
          <h3 className="min-w-0 flex-1 break-words text-base font-bold">{pick(zone)}</h3>
          {zone.node ? <OnlineBadge online={zone.node.online} /> : <Badge tone="slate">{tr("No device")}</Badge>}
          <ChevronRight aria-hidden className="-ml-1.5 size-5 shrink-0 text-muted-foreground" />
        </div>
        <div className="mt-4 flex gap-4 sm:gap-6">
          <div className="w-20 shrink-0 text-center sm:w-24">
            <Tank level={level?.quality === "good" ? level.value : null} dim={!zone.node?.online} className="w-full" />
            <p className="mt-2 text-lg leading-6 font-bold tabular-nums">
              {format.number(level?.value, 0)}
              <span className="ml-0.5 text-sm font-medium text-muted-foreground">%</span>
            </p>
            <p className="text-xs text-muted-foreground">{tr(METRICS.level)}</p>
            <Badge tone={tank.tone} className="mt-1 whitespace-normal">
              {tr(tank.text)}
            </Badge>
          </div>
          <div className="grid min-w-0 flex-1 content-start gap-4">
            {(["ph", "ec", "solution_temp"] as const).map((m) => (
              <MetricValue key={m} zone={zone} metric={m} />
            ))}
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5">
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
