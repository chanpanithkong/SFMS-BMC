"use client";

import { AlertTriangle, ArrowLeft, Bird, Power, RotateCcw } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart, MetricChart, type Point } from "@/components/charts";
import { Empty, Load, MetricTile, OnlineBadge, Segmented } from "@/components/common";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, PageHeader, PaginationBar, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { FAILSAFES, PART_TYPES, POULTRY_EVENTS, REASONS, SOURCES } from "@/lib/labels";
import type { Output, Paged, PoultryZone, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";
import { ZONE_THEMES } from "@/lib/zone-colors";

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
      <Link href="/poultry" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-primary hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All poultry zones")}
      </Link>

      <PageHeader
        title={pick(zone)}
        icon={Bird}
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
        <div className="rounded-xl border border-warning/40 bg-warning-soft p-4 text-sm text-warning">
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

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile
          label={tr("Air temperature")}
          value={r.temperature?.quality === "fault" ? tr("Fault") : format.number(r.temperature?.value, 1)}
          unit={r.temperature?.quality === "fault" ? undefined : "°C"}
          sub={tr("Fan ON above {on} °C / OFF below {off} °C", { on: zone.settings.fan_on, off: zone.settings.fan_off })}
          tone={r.temperature?.quality === "fault" ? "bad" : (r.temperature?.value ?? 0) >= zone.settings.fan_on ? "warn" : "neutral"}
        />
        <MetricTile
          label={tr("Humidity")}
          value={r.humidity?.quality === "fault" ? tr("Fault") : format.number(r.humidity?.value, 0)}
          unit={r.humidity?.quality === "fault" ? undefined : "%"}
          tone={r.humidity?.quality === "fault" ? "bad" : "neutral"}
        />
        <MetricTile
          label={tr("Brooder temperature")}
          value={r.brooder_temp?.quality === "fault" ? tr("Fault") : format.number(r.brooder_temp?.value, 1)}
          unit={r.brooder_temp?.quality === "fault" ? undefined : "°C"}
          sub={tr("Target {setpoint} °C", { setpoint })}
          tone={r.brooder_temp?.quality === "fault" ? "bad" : "neutral"}
        />
        <MetricTile
          label={tr("Drinking water temperature")}
          value={r.water_temp?.quality === "fault" ? tr("Fault") : format.number(r.water_temp?.value, 1)}
          unit={r.water_temp?.quality === "fault" ? undefined : "°C"}
          tone={r.water_temp?.quality === "fault" ? "bad" : "neutral"}
        />
      </div>

      {/* Outputs (role-aware: controls shown for user/admin, read-only for viewer) */}
      <Section title="Outputs" className={ZONE_THEMES.poultry.cardBg}>
        {zone.outputs.length ? (
          <div className="grid gap-3 sm:grid-cols-3">
            {zone.outputs.map((o) => {
              const disabled = !connected || !o.online || o.maintenance || busyId === o.id;
              return (
                <Card key={o.id} className="p-4">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold">{pick(o) || tr(PART_TYPES[o.type] ?? o.type)}</p>
                    <Badge tone={!o.online ? "neutral" : o.on ? "emerald" : "neutral"}>
                      <Power className="size-3" />
                      {!o.online ? tr("Offline") : o.on ? tr("ON") : tr("OFF")}
                    </Badge>
                  </div>
                  <p className="mt-2 text-xs text-muted-foreground">
                    {o.source ? tr(SOURCES[o.source] ?? FAILSAFES[o.source] ?? o.source) : "–"}
                    {o.remaining_sec ? ` · ${format.duration(o.remaining_sec)}` : ""}
                  </p>
                  {canControl && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      <Button variant={o.on ? "outline" : "primary"} size="sm" disabled={disabled} onClick={() => void sendOutput(o, o.on ? "off" : "on")}>
                        {o.on ? tr("Turn off") : tr("Turn on")}
                      </Button>
                      {o.source === "override" && (
                        <Button variant="outline" size="sm" disabled={disabled} onClick={() => void sendOutput(o, "auto")}>
                          {tr("Back to automatic")}
                        </Button>
                      )}
                    </div>
                  )}
                </Card>
              );
            })}
          </div>
        ) : (
          <Empty text="No outputs configured." />
        )}
      </Section>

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
            <MetricChart title="Air temperature" unit="°C" digits={1} points={readings.data?.series.temperature ?? []} from={from} to={anchor} gapMs={gap} limit={zone.settings.fan_on} />
            <MetricChart title="Humidity" unit="%" digits={0} points={readings.data?.series.humidity ?? []} from={from} to={anchor} gapMs={gap} />
            <MetricChart title="Brooder temperature" unit="°C" digits={1} points={readings.data?.series.brooder_temp ?? []} from={from} to={anchor} gapMs={gap} range={[setpoint - 1, setpoint + 1]} />
            <MetricChart title="Drinking water temperature" unit="°C" digits={1} points={readings.data?.series.water_temp ?? []} from={from} to={anchor} gapMs={gap} />
          </div>
          {zone.outputs.length > 0 && (
            <BarMetricChart
              title="Output status"
              data={zone.outputs.map((o) => ({
                label: pick(o) || tr(PART_TYPES[o.type] ?? o.type),
                value: o.on ? 1 : 0,
                color: o.on ? "#f59e0b" : "#cbd5e1",
                detail: !o.online ? tr("Offline") : o.on ? tr("ON") : tr("OFF"),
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
