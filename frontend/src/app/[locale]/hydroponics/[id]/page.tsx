"use client";

import { ArrowLeft, BatteryCharging, Droplets, FlaskConical, Gauge, Pause, Play, RotateCcw, ScrollText } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { MetricChart, type Mark, type Point } from "@/components/charts";
import { Empty, Load, MetricTile, OnlineBadge, Segmented } from "@/components/common";
import { PLACES, RangeBar, Tank } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, PageHeader, PaginationBar, Section, cn } from "@/components/ui";
import { BAR_TONES, hydroMetrics } from "@/components/zone-cards";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { CIRCULATION, DOSING, HYDRO_EVENTS, LIQUIDS, REASONS, TOPUP } from "@/lib/labels";
import type { Channel, HydroZone, Paged, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const DAY = 86400000;
const RANGES = {
  "24h": [DAY, "5m", 15 * 60000],
  "7d": [7 * DAY, "1h", 2.5 * 3600000],
  "30d": [30 * DAY, "1h", 2.5 * 3600000],
} as const;

export default function HydroponicsDetailPage() {
  const { id } = useParams<{ id: string }>();
  const zone = useApi<HydroZone>(`/hydroponics/zones/${id}`, ["device.", "sensor.", "hydro."]);
  return <Load of={zone}>{(z) => <HydroView zone={z} reload={zone.reload} />}</Load>;
}

function HydroView({ zone, reload }: { zone: HydroZone; reload: () => void }) {
  const { tr, pick, can, errorText } = useAuth();
  const { connected, notify } = useLive();
  const format = useFormat();
  const [busy, setBusy] = useState(false);
  const canControl = can("control");
  const { node, settings } = zone;

  const controlCirc = async (action: "run" | "pause") => {
    setBusy(true);
    try {
      await api(`/hydroponics/zones/${zone.id}/circulation/${action}`, "POST", { duration_sec: 600 });
      notify(tr("Command confirmed."));
      reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusy(false);
    }
  };
  const r = node?.readings ?? {};
  const st = node?.state;

  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;
  const period = `from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}`;

  const readings = useApi<{ series: Record<string, Point[]> }>(
    node ? `/devices/${node.id}/readings?${period}&interval=${interval}&metric=ph,ec,solution_temp,level` : null
  );
  const doses = useApi<Paged<ZoneEvent>>(`/hydroponics/zones/${zone.id}/events?type=dose&page_size=100&${period}`);

  const [page, setPage] = useState(1);
  const events = useApi<Paged<ZoneEvent>>(`/hydroponics/zones/${zone.id}/events?page=${page}&page_size=15`, ["hydro.", "device.state"]);

  const phMarks: Mark[] = (doses.data?.items ?? [])
    .filter((d) => d.details.channel === "ph_up" || d.details.channel === "ph_down")
    .map((d) => ({ ts: d.ts, label: tr(LIQUIDS[String(d.details.channel)] ?? String(d.details.channel)) }));

  const ecMarks: Mark[] = (doses.data?.items ?? [])
    .filter((d) => d.details.channel === "nutrient_a" || d.details.channel === "nutrient_b")
    .map((d) => ({ ts: d.ts, label: tr(LIQUIDS[String(d.details.channel)] ?? String(d.details.channel)) }));

  const channels: Channel[] = ["ph_up", "ph_down", "nutrient_a", "nutrient_b"];

  return (
    <div className="space-y-5">
      <Link href="/hydroponics" className="-mb-2 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All hydroponic zones")}
      </Link>

      <PageHeader
        title={pick(zone)}
        icon={PLACES.hydroponic.icon}
        tone={PLACES.hydroponic.tone}
        action={
          <div className="flex flex-wrap items-center gap-2">
            {canControl && node && (
              <>
                <Button variant="primary" disabled={busy || !connected || !node.online} onClick={() => void controlCirc("run")}>
                  <Play className="size-3.5" />
                  {tr("Run 10 min")}
                </Button>
                <Button variant="outline" disabled={busy || !connected || !node.online} onClick={() => void controlCirc("pause")}>
                  <Pause className="size-3.5" />
                  {tr("Pause 10 min")}
                </Button>
              </>
            )}
            {node && <OnlineBadge online={node.online} />}
          </div>
        }
      />

      {node && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {st?.circulation && (
            <Badge tone={st.circulation.on ? "emerald" : "amber"}>
              <Droplets className="size-3.5" />
              {tr(CIRCULATION[st.circulation.state] ?? st.circulation.state)}
              {st.circulation.remaining_sec ? ` · ${format.duration(st.circulation.remaining_sec)}` : ""}
            </Badge>
          )}
          {st?.tank && <Badge tone={st.tank === "ok" ? "emerald" : "red"}>{st.tank === "ok" ? tr("Tank OK") : tr("Tank water low")}</Badge>}
          {st?.flow_fault && <Badge tone="red">{tr("Pump on without flow")}</Badge>}
          {st?.supply && (
            <Badge tone={st.supply.mains ? "emerald" : "amber"}>
              <BatteryCharging className="size-3.5" />
              {st.supply.mains ? tr("Mains power") : tr("Backup power")}
              {st.supply.battery_v !== null ? ` (${st.supply.battery_v.toFixed(1)} V)` : ""}
            </Badge>
          )}
          <span className="text-muted-foreground tabular-nums">{tr("Last message: {time}", { time: format.seconds(node.last_seen_at) })}</span>
        </div>
      )}

      {/* Live metrics */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {hydroMetrics(r, settings).map((m) => (
          <MetricTile
            key={m.key}
            label={tr(m.label)}
            value={format.number(m.reading?.value, m.digits)}
            unit={m.unit || undefined}
            badge={m.key === "solution_temp" && (m.reading?.value ?? 0) >= settings.temp_critical ? { text: msg("Too high"), tone: "red" } : m.judged}
            sub={
              m.key === "solution_temp"
                ? tr("Warning {warn} °C · Critical {crit} °C", { warn: settings.temp_warning, crit: settings.temp_critical })
                : tr("Target {min} to {max}", { min: m.low, max: m.high })
            }
          >
            <RangeBar value={m.reading?.value} low={m.low} high={m.high} from={m.from} to={m.to} tone={BAR_TONES[m.judged.tone]} />
          </MetricTile>
        ))}
        <Card className="flex items-center justify-between gap-3 p-4">
          <div className="min-w-0">
            <p className="text-sm font-medium text-muted-foreground">{tr("Tank level")}</p>
            <p className="mt-1 text-3xl font-bold tabular-nums">
              {r.level?.quality === "fault" ? <span className="text-lg text-danger">{tr("Sensor fault")}</span> : format.number(r.level?.value, 0)}
              {r.level?.quality !== "fault" && <span className="ml-1 text-sm font-medium text-muted-foreground">%</span>}
            </p>
            <p className="mt-3 text-xs text-muted-foreground">{zone.level_litres !== null ? `${zone.level_litres} L / ${settings.tank_capacity_l} L` : `${settings.tank_capacity_l} L`}</p>
          </div>
          <Tank level={r.level?.quality === "fault" ? null : r.level?.value} dim={!node?.online} />
        </Card>
      </div>

      {/* Dosing & calibration status (read-only) */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Dosing" icon={FlaskConical}>
          {st?.dosing ? (
            <div className="space-y-3 text-sm">
              <div className="flex flex-wrap gap-2">
                <Badge tone={st.dosing.ph.auto ? "emerald" : "neutral"}>
                  {`pH: ${tr(DOSING[st.dosing.ph.state] ?? st.dosing.ph.state)}`}
                </Badge>
                <Badge tone={st.dosing.ec.auto ? "emerald" : "neutral"}>
                  {`EC: ${tr(DOSING[st.dosing.ec.state] ?? st.dosing.ec.state)}`}
                </Badge>
                {st.dosing.lockout_sec > 0 && (
                  <Badge tone="blue">{tr("Lockout")}: {format.duration(st.dosing.lockout_sec)}</Badge>
                )}
              </div>
              <ul className="grid gap-x-5 gap-y-3.5 sm:grid-cols-2">
                {channels.map((ch) => {
                  const used = Math.round((st.dosing!.used_ms[ch] ?? 0) / 1000);
                  const limited = st.dosing!.limited.includes(ch);
                  return (
                    <li key={ch}>
                      <div className="mb-1.5 flex justify-between gap-2 text-sm">
                        <span className="font-medium">{tr(LIQUIDS[ch])}</span>
                        <span className={cn("font-semibold tabular-nums", limited && "text-danger")}>{`${used} s / ${settings.daily_limit_sec} s`}</span>
                      </div>
                      <div aria-hidden className="h-2 overflow-hidden rounded-full bg-foreground/[0.08]">
                        <div className={cn("h-full rounded-full", limited ? "bg-danger" : "bg-hydro")} style={{ width: `${Math.min(100, (used / Math.max(1, settings.daily_limit_sec)) * 100)}%` }} />
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">{tr("No dosing data reported yet.")}</p>
          )}
        </Section>

        <Section title="Calibration and top-up" icon={Gauge}>
          <dl className="space-y-2.5 text-sm">
            <div className="flex flex-wrap justify-between gap-2">
              <dt className="text-muted-foreground">{tr("pH calibration")}</dt>
              <dd className="tabular-nums">
                {zone.calibration.ph?.calibrated_at ? format.date(zone.calibration.ph.calibrated_at) : tr("Not calibrated")}
                {zone.calibration.ph?.due && <Badge tone="amber" className="ml-2">{tr("Due")}</Badge>}
              </dd>
            </div>
            <div className="flex flex-wrap justify-between gap-2">
              <dt className="text-muted-foreground">{tr("EC calibration")}</dt>
              <dd className="tabular-nums">
                {zone.calibration.ec?.calibrated_at ? format.date(zone.calibration.ec.calibrated_at) : tr("Not calibrated")}
                {zone.calibration.ec?.due && <Badge tone="amber" className="ml-2">{tr("Due")}</Badge>}
              </dd>
            </div>
            {st?.topup && (
              <div className="flex flex-wrap justify-between gap-2">
                <dt className="text-muted-foreground">{tr("Top-up valve")}</dt>
                <dd>
                  <Badge tone={st.topup.state === "fault" ? "red" : st.topup.state === "filling" ? "emerald" : "neutral"}>
                    {tr(TOPUP[st.topup.state] ?? st.topup.state)}
                  </Badge>
                </dd>
              </div>
            )}
          </dl>
        </Section>
      </div>

      {/* History charts */}
      {node && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-bold tracking-tight">{tr("History")}</h2>
            <div className="flex items-center gap-2">
              <Segmented
                label="Period"
                value={range}
                onChange={(v) => {
                  setRange(v);
                  setAnchor(Date.now());
                }}
                options={[
                  ["24h", msg("24 hours")],
                  ["7d", msg("7 days")],
                  ["30d", msg("30 days")],
                ]}
              />
              <Button variant="outline" size="sm" onClick={() => setAnchor(Date.now())} aria-label={tr("Refresh")}>
                <RotateCcw className="size-3.5" />
              </Button>
            </div>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <MetricChart title="pH" unit="pH" digits={2} points={readings.data?.series.ph ?? []} from={from} to={anchor} gapMs={gap} range={[settings.ph_min, settings.ph_max]} marks={phMarks} />
            <MetricChart title="EC" unit="mS/cm" digits={2} points={readings.data?.series.ec ?? []} from={from} to={anchor} gapMs={gap} range={[settings.ec_min, settings.ec_max]} marks={ecMarks} />
            <MetricChart title="Solution temperature" unit="°C" digits={1} points={readings.data?.series.solution_temp ?? []} from={from} to={anchor} gapMs={gap} limit={settings.temp_warning} />
            <MetricChart title="Tank level" unit="%" digits={0} points={readings.data?.series.level ?? []} from={from} to={anchor} gapMs={gap} />
          </div>
        </div>
      )}

      {/* Recent events */}
      <Section title="Recent events" icon={ScrollText} flush>
        {events.data?.items.length ? (
          <ul className="divide-y divide-border/70 text-sm">
            {events.data.items.map((ev) => (
              <li key={ev.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge>{tr(HYDRO_EVENTS[ev.type] ?? ev.type)}</Badge>
                  {ev.details.channel ? <span className="font-medium">{tr(LIQUIDS[String(ev.details.channel)] ?? String(ev.details.channel))}</span> : null}
                  {ev.result && <span className="text-muted-foreground">{tr(REASONS[ev.result] ?? ev.result)}</span>}
                </div>
                <span className="text-xs text-muted-foreground tabular-nums">{format.dateTime(ev.ts)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <Empty text="No events recorded yet." />
        )}
        {events.data && <PaginationBar page={events.data.page} total={events.data.total} pageSize={events.data.page_size} onPage={setPage} />}
      </Section>
    </div>
  );
}
