"use client";

import { ArrowLeft, FlaskConical, Pause, Play, RotateCcw, Settings2, Sprout, Waves, Wrench } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useMemo, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { ZoneCameras } from "@/components/cameras";
import { type Mark, MetricChart, type Point } from "@/components/charts";
import { Confirm, Empty, Load, OnlineBadge, Segmented, useAction, useCountdown } from "@/components/common";
import { CirculationBadge, DIGITS, METRIC_KEYS, MetricValue, SupplyBadge } from "@/components/hydro";
import { CalibrationDialog, CirculationDialog, DoseDialog, MaintenanceDialog, SettingsDialog } from "@/components/hydro-dialogs";
import { PLACES, Tank } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, PageHeader, PaginationBar, Section, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { DOSING, HYDRO_EVENTS, LIQUIDS, METRICS, REASONS, TOPUP } from "@/lib/labels";
import type { Channel, HydroZone, Loop, Paged } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

interface HydroEvent {
  id: string;
  ts: string;
  type: string;
  result: string | null;
  details: Record<string, unknown>;
}
type Dialog = "run" | "pause" | "dose" | "calibrate" | "maintenance" | "settings";

const TOPUP_TONES = { off: "slate", ready: "emerald", waiting: "slate", filling: "blue", fault: "rose" } as const;
const DAY = 86400000;
const RANGES = { "24h": [DAY, "5m", 15 * 60000], "7d": [7 * DAY, "1h", 2.5 * 3600000], "30d": [30 * DAY, "1h", 2.5 * 3600000] } as const;

export default function ZonePage() {
  const { id } = useParams<{ id: string }>();
  const zone = useApi<HydroZone>(`/hydroponics/zones/${id}`, ["device.", "sensor.", "hydro."]);
  return <Load of={zone}>{(z) => <ZoneView zone={z} reload={zone.reload} />}</Load>;
}

function ZoneView({ zone, reload }: { zone: HydroZone; reload: () => void }) {
  const { tr, pick, can } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const format = useFormat();
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const node = zone.node;
  const state = node?.state ?? {};
  const usable = !!node?.online && connected;
  const overridden = ["paused", "manual_run"].includes(state.circulation?.state ?? "");
  const close = () => setDialog(null);
  // Turning it on again also opens the valve after a fill that stopped at its time limit (FR-HYDRO-11)
  const topup = (on: boolean) =>
    run(() => api(`/hydroponics/zones/${zone.id}/settings`, "PATCH", { auto_topup: on }).then(reload), on ? tr("Automatic top-up is on.") : tr("Automatic top-up is off."));

  return (
    <>
      <Link href="/hydroponics" className="mb-1 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary underline-offset-4 hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All hydroponic zones")}
      </Link>
      <PageHeader
        title={pick(zone)}
        icon={Sprout}
        tone={PLACES.hydroponic.tone}
        action={
          can("settings") && (
            <Button variant="outline" size="lg" onClick={() => setDialog("settings")}>
              <Settings2 className="size-4" />
              {tr("Settings")}
            </Button>
          )
        }
      />
      {node ? (
        <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
          <OnlineBadge online={node.online} />
          <span className="text-muted-foreground">{tr("Last message: {time}", { time: format.seconds(node.last_seen_at) })}</span>
          {!zone.settings_applied && <Badge tone="amber">{tr("New settings are not yet confirmed by the device")}</Badge>}
        </div>
      ) : (
        <p className="mb-4 rounded-xl border border-border bg-card p-5 text-sm">{tr("This zone has no device yet. An admin can register one under Devices.")}</p>
      )}

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {METRIC_KEYS.map((m) => (
          <Card key={m} className="flex flex-col p-4 sm:p-5">
            {m === "level" ? (
              <div className="flex flex-wrap items-end justify-between gap-3">
                <MetricValue zone={zone} metric={m} large />
                <Tank level={node?.readings.level?.quality === "good" ? node.readings.level.value : null} dim={!node?.online} className="h-24 w-20" />
              </div>
            ) : (
              <MetricValue zone={zone} metric={m} large />
            )}
            <p className="mt-auto pt-3 text-xs text-muted-foreground">
              {m === "ph" && tr("Target {min} to {max}", { min: zone.settings.ph_min, max: zone.settings.ph_max })}
              {m === "ec" && tr("Target {min} to {max}", { min: zone.settings.ec_min, max: zone.settings.ec_max })}
              {m === "solution_temp" && tr("Warning above {limit}", { limit: `${zone.settings.temp_warning} °C` })}
              {m === "level" && zone.level_litres !== null && tr("About {litres} L", { litres: zone.level_litres })}
            </p>
          </Card>
        ))}
      </div>

      <ZoneCameras zoneId={zone.id} className="mb-5" />
      <div className="mb-5 grid items-start gap-5 lg:grid-cols-2">
        <Section title="Circulation and power" icon={Waves}>
          <dl className="grid grid-cols-[auto_1fr] items-center gap-x-5 gap-y-3 text-sm">
            <dt className="text-muted-foreground">{tr("Pump")}</dt>
            <dd>
              <CirculationBadge zone={zone} />
            </dd>
            <dt className="text-muted-foreground">{tr("Flow")}</dt>
            <dd>{!node?.online ? "–" : state.flow ? tr("Water is flowing") : tr("No flow")}</dd>
            <dt className="text-muted-foreground">{tr("Tank")}</dt>
            <dd>{!node?.online ? "–" : state.tank === "low" ? <Badge tone="rose">{tr("Water low")}</Badge> : tr("Enough water")}</dd>
            <dt className="text-muted-foreground">{tr("Top-up valve")}</dt>
            <dd className="flex flex-wrap items-center gap-2">
              {node?.online && state.topup ? (
                <Badge tone={TOPUP_TONES[state.topup.state]} className="whitespace-normal">
                  {tr(TOPUP[state.topup.state])}
                </Badge>
              ) : (
                "–"
              )}
              {can("settings") && (zone.settings.auto_topup && state.topup?.state !== "fault" ? (
                <Button variant="outline" disabled={busy || !usable} onClick={() => void topup(false)}>
                  {tr("Turn off")}
                </Button>
              ) : (
                <Button variant="outline" disabled={busy || !usable} onClick={() => void topup(true)}>
                  {tr("Turn on")}
                </Button>
              ))}
            </dd>
            <dt className="text-muted-foreground">{tr("Supply")}</dt>
            <dd className="flex flex-wrap items-center gap-2">
              {node?.online ? <SupplyBadge supply={state.supply} /> : "–"}
              {node?.online && state.supply?.battery_v && <span className="tabular-nums">{`${state.supply.battery_v} V`}</span>}
            </dd>
            <dt className="text-muted-foreground">{tr("Programme")}</dt>
            <dd>
              {zone.settings.programme_mode === "continuous"
                ? tr("Always on")
                : tr("{on} min on, {off} min off", { on: zone.settings.day_on_min, off: zone.settings.day_off_min })}
            </dd>
          </dl>
          {can("circulation") && (
            <div className="mt-5 flex flex-wrap gap-2">
              {overridden ? (
                <Button size="lg" disabled={!usable || busy} onClick={() => void run(() => api(`/hydroponics/zones/${zone.id}/circulation/resume`, "POST").then(reload), tr("Back to the programme."))}>
                  <RotateCcw className="size-4" />
                  {tr("Back to programme")}
                </Button>
              ) : (
                <>
                  <Button size="lg" disabled={!usable || zone.settings.programme_mode === "continuous"} onClick={() => setDialog("run")}>
                    <Play className="size-4" />
                    {tr("Run the pump")}
                  </Button>
                  <Button size="lg" variant="outline" disabled={!usable} onClick={() => setDialog("pause")}>
                    <Pause className="size-4" />
                    {tr("Pause the pump")}
                  </Button>
                </>
              )}
              {can("maintenance") && node && (
                <Button size="lg" variant="outline" disabled={!usable} onClick={() => setDialog("maintenance")}>
                  <Wrench className="size-4" />
                  {tr("Maintenance mode")}
                </Button>
              )}
            </div>
          )}
        </Section>
        <Dosing zone={zone} usable={usable} reload={reload} onDose={() => setDialog("dose")} onCalibrate={() => setDialog("calibrate")} />
      </div>

      {node && <History zone={zone} nodeId={node.id} />}

      {(dialog === "run" || dialog === "pause") && <CirculationDialog zone={zone} action={dialog} onClose={close} onDone={reload} />}
      {dialog === "dose" && <DoseDialog zone={zone} onClose={close} onDone={reload} />}
      {dialog === "calibrate" && <CalibrationDialog zone={zone} onClose={close} onDone={reload} />}
      {dialog === "settings" && <SettingsDialog zone={zone} onClose={close} onDone={reload} />}
      {dialog === "maintenance" && node && (
        <MaintenanceDialog deviceId={node.id} name={`${pick(zone)} · ${pick(node)}`} active={(state.maintenance_sec ?? 0) > 0} onClose={close} onDone={reload} />
      )}
    </>
  );
}

function Dosing({ zone, usable, reload, onDose, onCalibrate }: { zone: HydroZone; usable: boolean; reload: () => void; onDose: () => void; onCalibrate: () => void }) {
  const { tr, pick, can } = useAuth();
  const { busy, run } = useAction();
  const format = useFormat();
  const [enable, setEnable] = useState<"ph" | "ec" | null>(null);
  const state = zone.node?.state;
  const dosing = zone.node?.online ? state?.dosing : undefined;
  const lockout = useCountdown(dosing?.lockout_sec, state?.ts);
  const set = (loop: "ph" | "ec", on: boolean) =>
    run(() => api(`/hydroponics/zones/${zone.id}/settings`, "PATCH", { [`auto_${loop}`]: on }).then(reload), on ? tr("Automatic dosing is on.") : tr("Automatic dosing is off."));

  const loop = (key: "ph" | "ec", title: string) => {
    const l: Loop | undefined = dosing?.[key];
    const auto = key === "ph" ? zone.settings.auto_ph : zone.settings.auto_ec;
    const stopped = l?.state === "no_effect";
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border py-2.5">
        <div className="min-w-0 space-y-1">
          <p className="text-sm font-medium">{tr(title)}</p>
          {l ? (
            <Badge tone={stopped ? "rose" : l.state === "blocked" ? "amber" : l.state === "off" ? "slate" : "emerald"} className="whitespace-normal">
              {tr(DOSING[l.state] ?? l.state)}
              {l.state === "blocked" && l.reason && `: ${tr(REASONS[l.reason] ?? l.reason)}`}
            </Badge>
          ) : (
            <Badge>{tr("Unknown")}</Badge>
          )}
        </div>
        {can("settings") && (
          <div className="flex flex-wrap gap-2">
            {(!auto || stopped) && (
              <Button variant="outline" size="lg" disabled={busy || !usable} onClick={() => setEnable(key)}>
                {tr("Turn on")}
              </Button>
            )}
            {auto && (
              <Button variant="outline" size="lg" disabled={busy || !usable} onClick={() => void set(key, false)}>
                {tr("Turn off")}
              </Button>
            )}
          </div>
        )}
      </div>
    );
  };

  return (
    <Section title="Dosing and calibration" icon={FlaskConical}>
      {loop("ph", msg("Automatic pH dosing"))}
      {loop("ec", msg("Automatic nutrient dosing"))}
      <div className="mt-3 space-y-3 text-sm">
        <p>
          {dosing?.active
            ? tr("Dosing now: {liquid}", { liquid: tr(LIQUIDS[dosing.active]) })
            : lockout > 0
              ? tr("Mixing. Next dose possible in {time}.", { time: format.duration(lockout) })
              : dosing
                ? tr("No mixing time is running.")
                : "–"}
        </p>
        {dosing && (
          <div>
            <p className="mb-1.5 text-muted-foreground">{tr("Used today, of at most {limit} s", { limit: zone.settings.daily_limit_sec })}</p>
            <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
              {(Object.keys(LIQUIDS) as Channel[]).map((c) => {
                const used = (dosing.used_ms[c] ?? 0) / 1000;
                return (
                  <li key={c}>
                    <div className="flex justify-between gap-2">
                      <span>{tr(LIQUIDS[c])}</span>
                      <span className="tabular-nums">{tr("{n} s", { n: Math.round(used) })}</span>
                    </div>
                    <div className="mt-1 h-2 overflow-hidden rounded-full bg-foreground/[0.09]" aria-hidden>
                      <div className="h-full rounded-full bg-primary" style={{ width: `${Math.min(100, (used / zone.settings.daily_limit_sec) * 100)}%` }} />
                    </div>
                    {dosing.limited.includes(c) && <p className="text-xs text-danger">{tr("Daily limit reached")}</p>}
                  </li>
                );
              })}
            </ul>
          </div>
        )}
        <dl className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-2 border-t border-border pt-3">
          {(["ph", "ec"] as const).map((p) => {
            const c = zone.calibration[p];
            return (
              <React.Fragment key={p}>
                <dt className="text-muted-foreground">{p === "ph" ? tr("pH calibration") : tr("EC calibration")}</dt>
                <dd className="flex flex-wrap items-center gap-2">
                  {c?.calibrated_at ? format.date(c.calibrated_at) : tr("Never")}
                  {c?.due && <Badge tone="amber">{tr("Calibration due")}</Badge>}
                </dd>
              </React.Fragment>
            );
          })}
        </dl>
        {can("dose") && (
          <div className="flex flex-wrap gap-2 pt-1">
            <Button size="lg" variant="outline" disabled={!usable || lockout > 0} onClick={onDose}>
              <FlaskConical className="size-4" />
              {tr("Manual dose")}
            </Button>
            <Button size="lg" variant="outline" disabled={!usable} onClick={onCalibrate}>
              {tr("Calibrate probes")}
            </Button>
          </div>
        )}
      </div>
      <Confirm
        open={enable !== null}
        title="Turn on automatic dosing"
        action="Turn on"
        busy={busy}
        onClose={() => setEnable(null)}
        onConfirm={async () => {
          if (enable) await set(enable, true);
          setEnable(null);
        }}
      >
        <p>
          {tr("Zone")}: <b>{pick(zone)}</b>
        </p>
        <p>{enable === "ph" ? tr("The device will add pH up or pH down when the pH leaves its target range.") : tr("The device will add nutrients A and B when the EC is below its target range.")}</p>
        <p>{tr("Check first that the bottles are full, the tubes are in the right bottle and the probe is calibrated.")}</p>
      </Confirm>
    </Section>
  );
}

function History({ zone, nodeId }: { zone: HydroZone; nodeId: string }) {
  const { tr } = useAuth();
  const format = useFormat();
  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;
  const period = `from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}`;
  const readings = useApi<{ series: Record<string, Point[]> }>(`/devices/${nodeId}/readings?${period}&interval=${interval}&metric=${METRIC_KEYS.join(",")}`);
  const doses = useApi<Paged<HydroEvent>>(`/hydroponics/zones/${zone.id}/events?type=dose&page_size=100&${period}`);
  const marks = useMemo<Mark[]>(
    () =>
      (doses.data?.items ?? []).map((e) => ({
        ts: e.ts,
        label: `${tr(LIQUIDS[String(e.details.channel)] ?? String(e.details.channel))} ${Number(e.details.duration_ms) / 1000} s`,
      })),
    [doses.data, tr]
  );
  const s = zone.settings;
  const units = { ph: "pH", ec: "mS/cm", solution_temp: "°C", level: "%" };

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-bold tracking-tight">{tr("History")}</h2>
        <div className="flex flex-wrap items-center gap-2">
          <Segmented
            label="Period"
            value={range}
            onChange={(r) => {
              setRange(r);
              setAnchor(Date.now());
            }}
            options={[
              ["24h", msg("24 hours")],
              ["7d", msg("7 days")],
              ["30d", msg("30 days")],
            ]}
          />
          <Button variant="outline" size="lg" onClick={() => setAnchor(Date.now())}>
            <RotateCcw className="size-4" />
            {tr("Refresh")}
          </Button>
        </div>
      </div>
      <Load of={readings}>
        {(d) => (
          <div className="mb-5 grid gap-5 xl:grid-cols-2">
            {METRIC_KEYS.map((m) => (
              <MetricChart
                key={m}
                title={METRICS[m]}
                unit={units[m]}
                digits={DIGITS[m]}
                points={d.series[m] ?? []}
                from={from}
                to={anchor}
                gapMs={gap}
                range={m === "ph" ? [s.ph_min, s.ph_max] : m === "ec" ? [s.ec_min, s.ec_max] : undefined}
                limit={m === "solution_temp" ? s.temp_warning : undefined}
                marks={m === "ph" ? marks.filter((_, i) => String(doses.data?.items[i].details.channel).startsWith("ph")) : m === "ec" ? marks.filter((_, i) => String(doses.data?.items[i].details.channel).startsWith("nutrient")) : []}
              />
            ))}
          </div>
        )}
      </Load>
      <Events zoneId={zone.id} format={format} />
    </>
  );
}

function Events({ zoneId, format }: { zoneId: string; format: ReturnType<typeof useFormat> }) {
  const { tr } = useAuth();
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const size = 10;
  const events = useApi<Paged<HydroEvent>>(`/hydroponics/zones/${zoneId}/events?page=${page}&page_size=${size}${type && `&type=${type}`}`, ["hydro."]);

  const describe = (e: HydroEvent) => {
    const d = e.details;
    const parts: string[] = [];
    if (d.channel) parts.push(tr(LIQUIDS[String(d.channel)] ?? String(d.channel)));
    if (d.duration_ms) parts.push(`${Number(d.duration_ms) / 1000} s`);
    if (d.probe) parts.push(d.probe === "ph" ? tr("pH probe") : tr("EC probe"));
    for (const key of ["trigger", "result", "reason"]) if (d[key]) parts.push(tr(REASONS[String(d[key])] ?? String(d[key])));
    if (e.type === "dose" && d.ph) parts.push(`pH ${Number(d.ph).toFixed(2)}`);
    if (e.type === "dose" && d.ec) parts.push(`EC ${Number(d.ec).toFixed(2)}`);
    return parts.join(" · ");
  };

  return (
    <Section
      title="Records"
      description="Doses, stops, pauses, calibrations and faults, with the time at which they happened."
      flush
      actions={
        <div className="w-48">
          <Select
            aria-label={tr("Type")}
            value={type}
            onChange={(e) => {
              setType(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{tr("All types")}</option>
            {Object.entries(HYDRO_EVENTS).map(([k, v]) => (
              <option key={k} value={k}>
                {tr(v)}
              </option>
            ))}
          </Select>
        </div>
      }
    >
      <Load of={events}>
        {(d) =>
          d.items.length ? (
            <div className="px-4 pb-3 sm:px-5">
              <ul className="divide-y divide-border/70 text-sm">
                {d.items.map((e) => (
                  <li key={e.id} className="grid gap-x-4 gap-y-0.5 py-3 sm:grid-cols-[11rem_9rem_1fr]">
                    <span className="text-muted-foreground tabular-nums">{format.seconds(e.ts)}</span>
                    <span className="font-semibold">{tr(HYDRO_EVENTS[e.type] ?? e.type)}</span>
                    <span className="min-w-0 break-words">{describe(e)}</span>
                  </li>
                ))}
              </ul>
              <PaginationBar page={page} totalPages={Math.max(1, Math.ceil(d.total / size))} totalItems={d.total} pageSize={size} onPageChange={setPage} />
            </div>
          ) : (
            <Empty text="No records yet." />
          )
        }
      </Load>
    </Section>
  );
}
