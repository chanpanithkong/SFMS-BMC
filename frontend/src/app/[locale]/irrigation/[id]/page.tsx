"use client";

import { ArrowLeft, CloudRain, Droplets, RotateCcw } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { MetricChart, type Point } from "@/components/charts";
import { Empty, Load, OnlineBadge, Segmented } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Button, PageHeader, PaginationBar, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { BED_MODES, BED_STATES, IRRIGATION_EVENTS, REASONS, TRIGGERS } from "@/lib/labels";
import type { IrrigationZone, Paged, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const DAY = 86400000;
const RANGES = {
  "24h": [DAY, "5m", 15 * 60000],
  "7d": [7 * DAY, "1h", 2.5 * 3600000],
  "30d": [30 * DAY, "1h", 2.5 * 3600000],
} as const;

export default function IrrigationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const zone = useApi<IrrigationZone>(`/irrigation/zones/${id}`, ["device.", "sensor.", "irrigation."]);
  return <Load of={zone}>{(z) => <GardenView zone={z} />}</Load>;
}

function GardenView({ zone }: { zone: IrrigationZone }) {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const { node, status } = zone;

  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;

  const bedsWithProbes = zone.beds.filter((b) => b.probe);
  const readings = useApi<{ series: Record<string, Point[]> }>(
    node && bedsWithProbes.length
      ? `/devices/${node.id}/readings?from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}&interval=${interval}&metric=${bedsWithProbes.map((b) => b.probe!.key).join(",")}`
      : null
  );

  const [page, setPage] = useState(1);
  const events = useApi<Paged<ZoneEvent>>(`/irrigation/zones/${zone.id}/events?page=${page}&page_size=15`, ["irrigation.", "device.state"]);

  return (
    <div className="space-y-5">
      <Link href="/irrigation" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-primary hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All gardens")}
      </Link>

      <PageHeader title={pick(zone)} icon={Droplets} action={node && <OnlineBadge online={node.online} />} />

      {node && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Badge>{zone.settings.source === "pump" ? tr("Water pump") : tr("Mains pressure")}</Badge>
          {status.tank && <Badge tone={status.tank === "ok" ? "emerald" : "red"}>{status.tank === "ok" ? tr("Tank OK") : tr("Tank water low")}</Badge>}
          {status.pump !== null && <Badge tone={status.pump ? "emerald" : "neutral"}>{status.pump ? tr("Pump ON") : tr("Pump OFF")}</Badge>}
          {status.rain && (
            <Badge tone="blue">
              <CloudRain className="size-3.5" />
              {tr("Rain")}
            </Badge>
          )}
          {status.rain_hold_sec ? <Badge tone="blue">{tr("Waiting after rain")}: {format.duration(status.rain_hold_sec)}</Badge> : null}
          <span className="text-muted-foreground tabular-nums">{tr("Last message: {time}", { time: format.seconds(node.last_seen_at) })}</span>
        </div>
      )}

      {/* Read-only beds list */}
      <Section title="Beds" flush>
        {zone.beds.length ? (
          <ul className="divide-y divide-border">
            {zone.beds.map((b) => {
              const usedMin = Math.round((b.used_sec ?? 0) / 60);
              return (
                <li key={b.id} className="space-y-2 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{pick(b)}</span>
                      <Badge tone={b.valve_on ? "emerald" : b.state === "queued" || b.state === "soaking" ? "blue" : "neutral"}>
                        {b.state ? tr(BED_STATES[b.state] ?? b.state) : tr("Idle")}
                      </Badge>
                      {b.remaining_sec ? <Badge tone="blue">{format.duration(b.remaining_sec)}</Badge> : null}
                    </div>
                    <div className="text-sm font-medium tabular-nums">
                      {b.probe ? (
                        b.moisture_fault ? (
                          <Badge tone="red">{tr("Probe fault")}</Badge>
                        ) : (
                          <span>{format.number(b.moisture, 0)} %</span>
                        )
                      ) : (
                        <span className="text-xs text-muted-foreground">{tr("No probe")}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground tabular-nums">
                    <span>{tr(BED_MODES[b.settings.mode] ?? b.settings.mode)}</span>
                    <span>
                      {`${tr("Today")}: ${usedMin} / ${b.settings.daily_limit_min} min`}
                    </span>
                    {b.next.length > 0 && (
                      <span>
                        {tr("Next")}: {format.dateTime(b.next[0])}
                      </span>
                    )}
                    {b.probe?.calibrated_at && (
                      <span>
                        {tr("Calibrated")}: {format.date(b.probe.calibrated_at)}
                      </span>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <Empty text="No beds configured yet." />
        )}
      </Section>

      {/* Soil moisture history */}
      {node && bedsWithProbes.length > 0 && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold">{tr("Soil moisture history")}</h2>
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
            {bedsWithProbes.map((b) => (
              <MetricChart
                key={b.id}
                title={pick(b)}
                unit="%"
                digits={0}
                points={readings.data?.series[b.probe!.key] ?? []}
                from={from}
                to={anchor}
                gapMs={gap}
                range={[b.settings.start_pct, b.settings.stop_pct]}
              />
            ))}
          </div>
        </div>
      )}

      {/* Recent events */}
      <Section title="Recent events" flush>
        {events.data?.items.length ? (
          <ul className="divide-y divide-border text-sm">
            {events.data.items.map((ev) => (
              <li key={ev.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge>{tr(IRRIGATION_EVENTS[ev.type] ?? ev.type)}</Badge>
                  {ev.details.trigger ? <span className="text-xs text-muted-foreground">{tr(TRIGGERS[String(ev.details.trigger)] ?? String(ev.details.trigger))}</span> : null}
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
