"use client";

import { ArrowLeft, BatteryCharging, Droplets, Pause, Play, RotateCcw, Sprout } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart, MetricChart, type Mark, type Point } from "@/components/charts";
import { Empty, Load, MetricTile, OnlineBadge, Segmented } from "@/components/common";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, PageHeader, PaginationBar, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { CIRCULATION, DOSING, HYDRO_EVENTS, LIQUIDS, REASONS, TOPUP } from "@/lib/labels";
import type { Channel, HydroZone, Paged, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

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
      <Link href="/hydroponics" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-primary hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All hydroponic zones")}
      </Link>

      <PageHeader
        title={pick(zone)}
        icon={Sprout}
        action={
          <div className="flex flex-wrap items-center gap-2">
            {canControl && node && (
              <>
                <Button variant="primary" size="sm" disabled={busy || !connected || !node.online} onClick={() => void controlCirc("run")}>
                  <Play className="size-3.5" />
                  {tr("Run 10 min")}
                </Button>
                <Button variant="outline" size="sm" disabled={busy || !connected || !node.online} onClick={() => void controlCirc("pause")}>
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
        <MetricTile
          label="pH"
          value={r.ph?.quality === "fault" ? tr("Fault") : format.number(r.ph?.value, 2)}
          sub={tr("Target {min} to {max}", { min: settings.ph_min, max: settings.ph_max })}
          tone={
            r.ph?.quality === "fault"
              ? "bad"
              : r.ph?.value !== null && r.ph?.value !== undefined && (r.ph.value < settings.ph_min || r.ph.value > settings.ph_max)
              ? "warn"
              : "ok"
          }
        />
        <MetricTile
          label="EC"
          value={r.ec?.quality === "fault" ? tr("Fault") : format.number(r.ec?.value, 2)}
          unit={r.ec?.quality === "fault" ? undefined : "mS/cm"}
          sub={tr("Target {min} to {max}", { min: settings.ec_min, max: settings.ec_max })}
          tone={
            r.ec?.quality === "fault"
              ? "bad"
              : r.ec?.value !== null && r.ec?.value !== undefined && (r.ec.value < settings.ec_min || r.ec.value > settings.ec_max)
              ? "warn"
              : "ok"
          }
        />
        <MetricTile
          label={tr("Solution temperature")}
          value={r.solution_temp?.quality === "fault" ? tr("Fault") : format.number(r.solution_temp?.value, 1)}
          unit={r.solution_temp?.quality === "fault" ? undefined : "°C"}
          sub={tr("Warning {warn} °C · Critical {crit} °C", { warn: settings.temp_warning, crit: settings.temp_critical })}
          tone={
            r.solution_temp?.quality === "fault" || (r.solution_temp?.value ?? 0) >= settings.temp_critical
              ? "bad"
              : (r.solution_temp?.value ?? 0) >= settings.temp_warning
              ? "warn"
              : "neutral"
          }
        />
        <MetricTile
          label={tr("Tank level")}
          value={r.level?.quality === "fault" ? tr("Fault") : format.number(r.level?.value, 0)}
          unit={r.level?.quality === "fault" ? undefined : "%"}
          sub={zone.level_litres !== null ? `${zone.level_litres} L / ${settings.tank_capacity_l} L` : `${settings.tank_capacity_l} L`}
          tone={r.level?.quality === "fault" ? "bad" : "neutral"}
        />
      </div>

      {/* Dosing & calibration status (read-only) */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Dosing" className={ZONE_THEMES.hydroponic.cardBg}>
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
              <div className="grid grid-cols-2 gap-2 text-xs tabular-nums">
                {channels.map((ch) => {
                  const usedSec = Math.round((st.dosing!.used_ms[ch] ?? 0) / 1000);
                  return (
                    <div key={ch} className="rounded-lg border border-border px-3 py-2">
                      <span className="text-muted-foreground">{tr(LIQUIDS[ch])}</span>
                      <p className="mt-0.5 font-semibold">
                        {`${usedSec} s / ${settings.daily_limit_sec} s`}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">{tr("No dosing data reported yet.")}</p>
          )}
        </Section>

        <Section title="Calibration and top-up">
          <dl className="space-y-2.5 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted-foreground">{tr("pH calibration")}</dt>
              <dd className="tabular-nums">
                {zone.calibration.ph?.calibrated_at ? format.date(zone.calibration.ph.calibrated_at) : tr("Not calibrated")}
                {zone.calibration.ph?.due && <Badge tone="amber" className="ml-2">{tr("Due")}</Badge>}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted-foreground">{tr("EC calibration")}</dt>
              <dd className="tabular-nums">
                {zone.calibration.ec?.calibrated_at ? format.date(zone.calibration.ec.calibrated_at) : tr("Not calibrated")}
                {zone.calibration.ec?.due && <Badge tone="amber" className="ml-2">{tr("Due")}</Badge>}
              </dd>
            </div>
            {st?.topup && (
              <div className="flex justify-between">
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
            <h2 className="text-base font-semibold">{tr("History")}</h2>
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
          {st?.dosing && (
            <BarMetricChart
              title="Daily dosing usage"
              unit="s"
              limit={settings.daily_limit_sec}
              limitLabel={msg("Daily limit {limit} s")}
              data={channels.map((ch) => ({
                label: tr(LIQUIDS[ch]),
                value: Math.round((st.dosing!.used_ms[ch] ?? 0) / 1000),
                color: st.dosing!.limited.includes(ch) ? "#e11d48" : "#10b981",
              }))}
            />
          )}
        </div>
      )}

      {/* Recent events */}
      <Section title="Recent events" flush>
        {events.data?.items.length ? (
          <ul className="divide-y divide-border text-sm">
            {events.data.items.map((ev) => (
              <li key={ev.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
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
