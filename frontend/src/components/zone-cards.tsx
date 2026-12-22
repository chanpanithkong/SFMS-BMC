"use client";

import { ArrowRight, BatteryCharging, CloudRain, CupSoda, Droplet, Fan, Heater, Lightbulb, type LucideIcon, Power, Thermometer, TriangleAlert, Zap } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { OnlineBadge } from "@/components/common";
import { Bubble, PLACES, RangeBar, Tank } from "@/components/kit";
import { Badge, Card, type Tone, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { BED_STATES, CIRCULATION } from "@/lib/labels";
import type { Bed, HydroSettings, Output, Reading, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export const OUTPUT_ICONS: Record<string, LucideIcon> = { lamp: Lightbulb, lights: Lightbulb, fan: Fan, heat_lamp: Heater, appliance: Zap };

export function zoneHref(z: Zone) {
  return z.type === "house" ? "/house" : `${PLACES[z.type].href}/${z.id}`;
}

/** Does this place need somebody to look at it? */
export function zoneHealthy(z: Zone) {
  const node = z.nodes[0];
  if (!node) return true;
  return node.online && node.state.tank !== "low" && !node.state.flow_fault && !node.state.failsafes?.length && node.state.supply?.mains !== false;
}

type Judged = { text: string; tone: Tone };

/** A measured value in words: too low, in range or too high. */
export function judge(reading: Reading | undefined, low: number, high: number): Judged {
  if (!reading) return { text: msg("No data"), tone: "neutral" };
  if (reading.quality === "fault" || reading.value === null) return { text: msg("Sensor fault"), tone: "red" };
  if (reading.value < low) return { text: msg("Too low"), tone: "amber" };
  if (reading.value > high) return { text: msg("Too high"), tone: "amber" };
  return { text: msg("In range"), tone: "emerald" };
}

export const BAR_TONES: Record<Tone, string> = { emerald: "emerald", amber: "amber", red: "rose", blue: "slate", neutral: "slate" };

export function hydroMetrics(r: Record<string, Reading>, s: HydroSettings) {
  const span = (low: number, high: number) => ({ low, high, from: low - (high - low), to: high + (high - low) });
  return [
    { key: "ph", label: "pH", unit: "", digits: 2, reading: r.ph, ...span(s.ph_min, s.ph_max) },
    { key: "ec", label: "EC", unit: "mS/cm", digits: 2, reading: r.ec, ...span(s.ec_min, s.ec_max) },
    { key: "solution_temp", label: msg("Solution temperature"), unit: "°C", digits: 1, reading: r.solution_temp, low: 15, high: s.temp_warning, from: 15, to: Math.max(s.temp_critical, s.temp_warning) + 4 },
  ].map((m) => ({ ...m, judged: judge(m.reading, m.key === "solution_temp" ? -Infinity : m.low, m.high) }));
}

/** Moisture of the soil, with the points at which watering starts and stops. */
export function MoistureBar({ bed }: { bed: Bed }) {
  return (
    <div aria-hidden className="relative h-2.5 overflow-hidden rounded-full bg-foreground/[0.09]">
      <span className="absolute inset-y-0 left-0 rounded-full bg-irrigation transition-[width] duration-700" style={{ width: `${Math.max(0, Math.min(100, bed.moisture ?? 0))}%` }} />
      {[bed.settings.start_pct, bed.settings.stop_pct].map((p) => (
        <span key={p} className="absolute inset-y-0 w-1 -translate-x-1/2 border-x border-card bg-foreground/60" style={{ left: `${p}%` }} />
      ))}
    </div>
  );
}

/** One lamp, fan or appliance as a chip: coloured when it is on. */
function OutputChip({ output: o, solid }: { output: Output; solid: string }) {
  const { tr, pick } = useAuth();
  const Icon = OUTPUT_ICONS[o.type] ?? Power;
  const on = o.online && !!o.on;
  return (
    <li className="flex min-w-0 items-center gap-2.5 rounded-lg bg-foreground/[0.035] p-2.5">
      <span aria-hidden className={cn("grid size-9 shrink-0 place-items-center rounded-md", on ? `${solid} text-white` : "bg-foreground/[0.07] text-muted-foreground")}>
        <Icon className="size-4" />
      </span>
      <span className="min-w-0">
        <span className="block break-words text-sm font-semibold">{pick(o)}</span>
        <span className={cn("block text-xs", on ? "font-semibold text-foreground" : "text-muted-foreground")}>{!o.online ? tr("Offline") : on ? tr("On") : tr("Off")}</span>
      </span>
    </li>
  );
}

function CoopValue({ icon: Icon, label, reading, digits, unit }: { icon: LucideIcon; label: string; reading: Reading | undefined; digits: number; unit: string }) {
  const { tr } = useAuth();
  const format = useFormat();
  const fault = reading?.quality === "fault";
  return (
    <div className="min-w-0 rounded-lg bg-foreground/[0.035] p-3">
      <p className="flex items-start gap-1.5 text-xs font-medium text-muted-foreground">
        <Icon aria-hidden className="mt-px size-4 shrink-0 text-poultry" />
        <span className="min-w-0 break-words">{tr(label)}</span>
      </p>
      <p className={cn("mt-1 text-xl font-bold tabular-nums", fault && "text-base text-danger")}>
        {fault ? tr("Sensor fault") : format.number(reading?.value, digits)}
        {!fault && <span className="ml-1 text-sm font-medium text-muted-foreground">{unit}</span>}
      </p>
    </div>
  );
}

function Body({ zone: z }: { zone: Zone }) {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const node = z.nodes[0];
  const r = node?.readings ?? {};
  const st = node?.state;

  if (z.type === "hydroponic" && z.hydro) {
    const fault = r.level?.quality === "fault";
    return (
      <>
        <div className="flex gap-4">
          <div className="flex shrink-0 flex-col items-center text-center">
            <Tank level={fault ? null : r.level?.value} dim={!node?.online} className="h-24 w-20" />
            <p className="mt-2 text-lg leading-tight font-bold tabular-nums">{fault ? "–" : `${format.number(r.level?.value, 0)} %`}</p>
            <p className="text-xs text-muted-foreground">{tr("Tank level")}</p>
          </div>
          <ul className="min-w-0 flex-1 space-y-3">
            {hydroMetrics(r, z.hydro.settings).map((m) => (
              <li key={m.key}>
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
                  <span className="min-w-0 text-xs text-muted-foreground">
                    {tr(m.label)} <b className="text-base text-foreground tabular-nums">{format.number(m.reading?.value, m.digits)}</b> {m.unit}
                  </span>
                  <Badge tone={m.judged.tone}>{tr(m.judged.text)}</Badge>
                </div>
                <RangeBar value={m.reading?.value} low={m.low} high={m.high} from={m.from} to={m.to} tone={BAR_TONES[m.judged.tone]} />
              </li>
            ))}
          </ul>
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5">
          {st?.circulation && <Badge tone={st.circulation.on ? "emerald" : "amber"}>{tr(CIRCULATION[st.circulation.state] ?? st.circulation.state)}</Badge>}
          {st?.tank === "low" && <Badge tone="red">{tr("Tank water low")}</Badge>}
          {st?.flow_fault && <Badge tone="red">{tr("Pump on without flow")}</Badge>}
          {st?.supply && !st.supply.mains && (
            <Badge tone="amber">
              <BatteryCharging className="size-3.5" aria-hidden />
              {tr("Backup power")}
            </Badge>
          )}
        </div>
      </>
    );
  }

  if (z.type === "poultry") {
    const failsafes = st?.failsafes ?? [];
    return (
      <>
        <div className="grid grid-cols-2 gap-2.5">
          <CoopValue icon={Thermometer} label={msg("Air temperature")} reading={r.temperature} digits={1} unit="°C" />
          <CoopValue icon={Droplet} label={msg("Humidity")} reading={r.humidity} digits={0} unit="%" />
          <CoopValue icon={Heater} label={msg("Brooder temperature")} reading={r.brooder_temp} digits={1} unit="°C" />
          <CoopValue icon={CupSoda} label={msg("Drinking water temperature")} reading={r.water_temp} digits={1} unit="°C" />
        </div>
        {failsafes.length > 0 && (
          <Badge tone="amber" className="mt-4">
            <TriangleAlert className="size-3.5" aria-hidden />
            {`${tr("Active safety rules")}: ${failsafes.length}`}
          </Badge>
        )}
      </>
    );
  }

  if (z.type === "house") {
    return z.outputs?.length ? (
      <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,10rem),1fr))] gap-2.5">
        {z.outputs.map((o) => (
          <OutputChip key={o.id} output={o} solid={PLACES.house.solid} />
        ))}
      </ul>
    ) : (
      <p className="text-sm text-muted-foreground">{tr("No outputs configured in this zone.")}</p>
    );
  }

  const irr = z.irrigation;
  if (!irr) return null;
  return (
    <>
      <ul className="space-y-3.5">
        {irr.beds.map((b) => (
          <li key={b.id}>
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-sm">
              <span className="font-semibold">{pick(b)}</span>
              <span className="flex items-center gap-2">
                {b.state && b.state !== "idle" && <Badge tone="blue">{tr(BED_STATES[b.state] ?? b.state)}</Badge>}
                <span className="font-semibold tabular-nums">{!b.probe ? <span className="text-xs font-normal text-muted-foreground">{tr("No probe")}</span> : b.moisture_fault ? <Badge tone="red">{tr("Probe fault")}</Badge> : `${format.number(b.moisture, 0)} %`}</span>
              </span>
            </div>
            {b.probe && !b.moisture_fault && <MoistureBar bed={b} />}
          </li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap gap-1.5">
        {irr.status.tank === "low" && <Badge tone="red">{tr("Tank water low")}</Badge>}
        {irr.status.leak && <Badge tone="red">{tr("Water leak")}</Badge>}
        {irr.status.rain && (
          <Badge tone="blue">
            <CloudRain className="size-3.5" aria-hidden />
            {tr("Rain")}
          </Badge>
        )}
      </div>
    </>
  );
}

/** One place on the overview and on the list pages. The whole card opens it. */
export function ZoneCard({ zone: z }: { zone: Zone }) {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const place = PLACES[z.type];
  const node = z.nodes[0];
  return (
    <Link href={zoneHref(z)} className="group block h-full rounded-xl">
      <Card className={cn("flex h-full flex-col p-4 transition-all duration-200 group-hover:-translate-y-0.5 group-hover:shadow-lg sm:p-5", !zoneHealthy(z) && "border-2 border-warning/60")}>
        <div className="mb-4 flex items-center gap-3">
          <Bubble icon={place.icon} tone={place.tone} />
          <div className="min-w-0 flex-1">
            <h2 className="break-words text-base font-bold">{pick(z)}</h2>
            <p className="text-xs text-muted-foreground">{tr(place.label)}</p>
          </div>
          {node ? <OnlineBadge online={node.online} /> : <Badge>{tr("No device")}</Badge>}
        </div>
        <Body zone={z} />
        <div className="mt-auto flex items-center justify-between gap-2 pt-4 text-xs text-muted-foreground">
          <span className="tabular-nums">{node ? format.seconds(node.last_seen_at) : ""}</span>
          <span className="inline-flex items-center gap-1 text-sm font-semibold text-primary">
            {tr("Open")}
            <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-0.5" />
          </span>
        </div>
      </Card>
    </Link>
  );
}
