"use client";

import { AlertTriangle, ArrowLeft, Power, RotateCcw, ScrollText, ToggleRight } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { MetricChart, type Point } from "@/components/charts";
import { Empty, Load, MetricTile, OnlineBadge, Segmented } from "@/components/common";
import { Bubble, PLACES } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, PageHeader, PaginationBar, Section, cn } from "@/components/ui";
import { judge, OUTPUT_ICONS } from "@/components/zone-cards";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { FAILSAFES, PART_TYPES, POULTRY_EVENTS, REASONS, SOURCES } from "@/lib/labels";
import type { Output, Paged, PoultryZone, Reading, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const DAY = 86400000;
const RANGES = {
  "24h": [DAY, "5m", 15 * 60000],
  "7d": [7 * DAY, "1h", 2.5 * 3600000],
  "30d": [30 * DAY, "1h", 2.5 * 3600000],
} as const;

export default function PoultryDetailPage() {
  const { id } = useParams<{ id: string }>();
  const zone = useApi<PoultryZone>(`/poultry/zones/${id}`, ["device.", "sensor."]);
  return <Load of={zone}>{(z) => <PoultryView zone={z} reload={zone.reload} />}</Load>;
}

/** A value without limits: only whether its sensor works. */
function plain(reading: Reading | undefined) {
  const judged = judge(reading, -Infinity, Infinity);
  return judged.tone === "emerald" ? undefined : judged;
}

function PoultryView({ zone, reload }: { zone: PoultryZone; reload: () => void }) {
  const { tr, pick, can, errorText } = useAuth();
  const { connected, notify } = useLive();
  const format = useFormat();
  const [busyId, setBusyId] = useState<string | null>(null);
  const canControl = can("control");
  const { node } = zone;

  const sendOutput = async (o: Output, action: "on" | "off" | "auto") => {
    setBusyId(o.id);
    try {
      await api(`/devices/${o.id}/commands`, "POST", action === "auto" ? { action } : { action, duration_sec: 3600 });
      notify(tr("Command confirmed."));
      reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
    }
  };
  const r = node?.readings ?? {};
  const failsafes = node?.state.failsafes ?? [];

  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;

  const readings = useApi<{ series: Record<string, Point[]> }>(
    node
      ? `/devices/${node.id}/readings?from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}&interval=${interval}&metric=temperature,humidity,brooder_temp,water_temp`
      : null
  );

  const [page, setPage] = useState(1);
  const events = useApi<Paged<ZoneEvent>>(`/poultry/zones/${zone.id}/events?page=${page}&page_size=15`, ["device.state"]);

  const setpoint = node?.state.setpoint ?? zone.settings.lamp_setpoint;

  return (
    <div className="space-y-5">
      <Link href="/poultry" className="-mb-2 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All poultry zones")}
      </Link>

      <PageHeader
        title={pick(zone)}
        icon={PLACES.poultry.icon}
        tone={PLACES.poultry.tone}
        action={node && <OnlineBadge online={node.online} />}
      />

      {node && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span className="tabular-nums">{tr("Last message: {time}", { time: format.seconds(node.last_seen_at) })}</span>
          {zone.flock_day !== null && <Badge tone="blue">{tr("Flock day {day}", { day: zone.flock_day })}</Badge>}
          <Badge>{`${tr("Lighting")}: ${zone.settings.lights_on} (${zone.settings.light_hours} h)`}</Badge>
        </div>
      )}

      {failsafes.length > 0 && (
        <div className="rounded-xl bg-warning-soft p-4 text-sm text-warning">
          <p className="mb-1 flex items-center gap-2 font-semibold">
            <AlertTriangle className="size-4 shrink-0" />
            {tr("Active safety rules")}
          </p>
          <ul className="list-disc space-y-0.5 pl-5 text-xs">
            {failsafes.map((f) => (
              <li key={f}>{tr(FAILSAFES[f] ?? f)}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricTile
          label={tr("Air temperature")}
          value={format.number(r.temperature?.value, 1)}
          unit="°C"
          badge={judge(r.temperature, -Infinity, zone.settings.fan_on)}
          sub={tr("Fan ON above {on} °C / OFF below {off} °C", { on: zone.settings.fan_on, off: zone.settings.fan_off })}
        />
        <MetricTile label={tr("Humidity")} value={format.number(r.humidity?.value, 0)} unit="%" badge={plain(r.humidity)} />
        <MetricTile
          label={tr("Brooder temperature")}
          value={format.number(r.brooder_temp?.value, 1)}
          unit="°C"
          badge={judge(r.brooder_temp, setpoint - 2, setpoint + 2)}
          sub={tr("Target {setpoint} °C", { setpoint })}
        />
        <MetricTile label={tr("Drinking water temperature")} value={format.number(r.water_temp?.value, 1)} unit="°C" badge={plain(r.water_temp)} />
      </div>

      {/* Outputs (role-aware: controls shown for user/admin, read-only for viewer) */}
      <Section title="Outputs" icon={ToggleRight}>
        {zone.outputs.length ? (
          <ul className="grid gap-3 md:grid-cols-3">
            {zone.outputs.map((o) => {
              const on = o.online && !!o.on;
              const mode = o.source === "override" ? (o.on ? "on" : "off") : "auto";
              const name = pick(o) || tr(PART_TYPES[o.type] ?? o.type);
              return (
                <li key={o.id} className={cn("flex flex-col rounded-xl border p-4", on ? "border-poultry/50 bg-poultry/[0.07]" : "border-border/70 bg-foreground/[0.02]")}>
                  <div className="flex items-center gap-3">
                    <Bubble icon={OUTPUT_ICONS[o.type] ?? Power} tone={on ? "bg-poultry text-white" : "bg-foreground/[0.07] text-muted-foreground"} />
                    <p className="min-w-0 flex-1 break-words font-bold">{name}</p>
                    <Badge tone={on ? "emerald" : "neutral"}>{!o.online ? tr("Offline") : on ? tr("On") : tr("Off")}</Badge>
                  </div>
                  <p className="mt-3 text-xs text-muted-foreground">
                    {o.source ? tr(SOURCES[o.source] ?? FAILSAFES[o.source] ?? o.source) : "–"}
                    {o.remaining_sec ? ` · ${format.duration(o.remaining_sec)}` : ""}
                  </p>
                  {canControl && (
                    <div role="group" aria-label={name} className="mt-3 grid grid-cols-3 rounded-lg bg-foreground/[0.06] p-1">
                      {(["auto", "on", "off"] as const).map((m) => (
                        <button
                          key={m}
                          type="button"
                          aria-pressed={mode === m}
                          disabled={!connected || !o.online || o.maintenance || busyId === o.id}
                          onClick={() => mode !== m && void sendOutput(o, m)}
                          className={cn(
                            "min-h-11 cursor-pointer rounded-md px-1 text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-50",
                            mode === m ? "bg-primary font-bold text-primary-foreground shadow-sm" : "font-medium text-muted-foreground hover:bg-card hover:text-foreground"
                          )}
                        >
                          {m === "auto" ? tr("Auto") : m === "on" ? tr("On") : tr("Off")}
                        </button>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        ) : (
          <Empty text="No outputs configured." />
        )}
        {canControl && zone.outputs.length > 0 && <p className="mt-4 text-xs text-muted-foreground">{tr("On and Off by hand last 60 minutes. Then the automatic rules continue.")}</p>}
      </Section>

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
            <MetricChart title="Air temperature" unit="°C" digits={1} points={readings.data?.series.temperature ?? []} from={from} to={anchor} gapMs={gap} limit={zone.settings.fan_on} />
            <MetricChart title="Humidity" unit="%" digits={0} points={readings.data?.series.humidity ?? []} from={from} to={anchor} gapMs={gap} />
            <MetricChart title="Brooder temperature" unit="°C" digits={1} points={readings.data?.series.brooder_temp ?? []} from={from} to={anchor} gapMs={gap} range={[setpoint - 1, setpoint + 1]} />
            <MetricChart title="Drinking water temperature" unit="°C" digits={1} points={readings.data?.series.water_temp ?? []} from={from} to={anchor} gapMs={gap} />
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
                  <Badge>{tr(POULTRY_EVENTS[ev.type] ?? ev.type)}</Badge>
                  {ev.result && <span>{tr(REASONS[ev.result] ?? ev.result)}</span>}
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
