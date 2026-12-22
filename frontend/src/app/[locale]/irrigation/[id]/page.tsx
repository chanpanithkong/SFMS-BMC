"use client";

import { ArrowLeft, CloudRain, Droplets, RotateCcw, ScrollText, Square, Trees } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { MetricChart, type Mark, type Point } from "@/components/charts";
import { Empty, Load, OnlineBadge, Segmented } from "@/components/common";
import { Bubble, PLACES } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, PageHeader, PaginationBar, Section, cn } from "@/components/ui";
import { MoistureBar } from "@/components/zone-cards";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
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
  return <Load of={zone}>{(z) => <GardenView zone={z} reload={zone.reload} />}</Load>;
}

function GardenView({ zone, reload }: { zone: IrrigationZone; reload: () => void }) {
  const { tr, pick, can, errorText } = useAuth();
  const { connected, notify } = useLive();
  const format = useFormat();
  const [busyId, setBusyId] = useState<string | null>(null);
  const canControl = can("control");
  const { node, status } = zone;

  const runBed = async (bedId: string) => {
    setBusyId(bedId);
    try {
      await api(`/irrigation/zones/${zone.id}/beds/${bedId}/run`, "POST", { duration_sec: 600 });
      notify(tr("Watering starts."));
      reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
    }
  };

  const stopBed = async (bedId: string) => {
    setBusyId(bedId);
    try {
      await api(`/irrigation/zones/${zone.id}/beds/${bedId}/stop`, "POST");
      notify(tr("Watering stopped."));
      reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
    }
  };

  const stopAll = async () => {
    setBusyId("all");
    try {
      await api(`/irrigation/zones/${zone.id}/stop-all`, "POST");
      notify(tr("All watering stopped."));
      reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
    }
  };

  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;

  const bedsWithProbes = zone.beds.filter((b) => b.probe);
  const period = `from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}`;
  const readings = useApi<{ series: Record<string, Point[]> }>(
    node && bedsWithProbes.length
      ? `/devices/${node.id}/readings?${period}&interval=${interval}&metric=${bedsWithProbes.map((b) => b.probe!.key).join(",")}`
      : null
  );
  const runs = useApi<Paged<ZoneEvent>>(`/irrigation/zones/${zone.id}/events?type=irrigation&page_size=100&${period}`);

  const [page, setPage] = useState(1);
  const events = useApi<Paged<ZoneEvent>>(`/irrigation/zones/${zone.id}/events?page=${page}&page_size=15`, ["irrigation.", "device.state"]);

  return (
    <div className="space-y-5">
      <Link href="/irrigation" className="-mb-2 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All gardens")}
      </Link>

      <PageHeader
        title={pick(zone)}
        icon={PLACES.irrigation.icon}
        tone={PLACES.irrigation.tone}
        action={
          <div className="flex flex-wrap items-center gap-2">
            {canControl && node && (
              <Button variant="danger" disabled={busyId === "all" || !connected || !node.online} onClick={() => void stopAll()}>
                <Square className="size-3.5" />
                {tr("Stop all")}
              </Button>
            )}
            {node && <OnlineBadge online={node.online} />}
          </div>
        }
      />

      {node && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Badge>{zone.settings.source === "pump" ? tr("Water pump") : tr("Mains pressure")}</Badge>
          {status.tank && <Badge tone={status.tank === "ok" ? "emerald" : "red"}>{status.tank === "ok" ? tr("Tank OK") : tr("Tank water low")}</Badge>}
          {status.leak && <Badge tone="red">{tr("Water leak")}</Badge>}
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

      {/* Beds list (role-aware: Water/Stop controls for user/admin, read-only for viewer) */}
      <Section title="Beds" icon={Trees}>
        {zone.beds.length ? (
          <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {zone.beds.map((b) => {
              const usedMin = Math.round((b.used_sec ?? 0) / 60);
              const limit = b.settings.daily_limit_min;
              const busy = b.valve_on || (!!b.state && ["queued", "opening", "soaking"].includes(b.state));
              const disabled = !connected || !node?.online || busyId === b.id;
              return (
                <li key={b.id} className={cn("flex min-w-0 flex-col rounded-xl border p-4", b.valve_on ? "border-irrigation/50 bg-irrigation/[0.08]" : "border-border/70 bg-foreground/[0.02]")}>
                  <div className="flex items-start gap-3">
                    <Bubble icon={Trees} tone={b.valve_on ? "bg-irrigation text-white" : PLACES.irrigation.tone} />
                    <div className="min-w-0 flex-1">
                      <h3 className="break-words font-bold">{pick(b)}</h3>
                      <p className="text-xs text-muted-foreground">{tr(BED_MODES[b.settings.mode] ?? b.settings.mode)}</p>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    <Badge tone={b.valve_on ? "emerald" : busy ? "blue" : "neutral"}>{b.state ? tr(BED_STATES[b.state] ?? b.state) : tr("Idle")}</Badge>
                    {b.remaining_sec ? <Badge tone="blue">{format.duration(b.remaining_sec)}</Badge> : null}
                    {b.probe && b.moisture_fault && <Badge tone="red">{tr("Probe fault")}</Badge>}
                  </div>
                  {b.probe && !b.moisture_fault ? (
                    <div className="mt-4">
                      <div className="mb-1.5 flex items-baseline justify-between text-sm">
                        <span className="text-muted-foreground">{tr("Soil moisture")}</span>
                        <span className="text-xl font-bold tabular-nums">{format.number(b.moisture, 0)} %</span>
                      </div>
                      <MoistureBar bed={b} />
                    </div>
                  ) : (
                    !b.probe && <p className="mt-4 text-sm text-muted-foreground">{tr("No probe")}</p>
                  )}
                  <dl className="mt-4 mb-4 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs tabular-nums [&>dt]:text-muted-foreground">
                    <dt>{tr("Today")}</dt>
                    <dd className={cn("font-medium", usedMin >= limit && "text-danger")}>{`${usedMin} / ${format.duration(limit * 60)}`}</dd>
                    {b.next.length > 0 && (
                      <>
                        <dt>{tr("Next")}</dt>
                        <dd className="font-medium">{format.dateTime(b.next[0])}</dd>
                      </>
                    )}
                    {b.probe?.calibrated_at && (
                      <>
                        <dt>{tr("Calibrated")}</dt>
                        <dd className="font-medium">{format.date(b.probe.calibrated_at)}</dd>
                      </>
                    )}
                  </dl>
                  {canControl &&
                    node &&
                    (busy ? (
                      <Button variant="outline" className="mt-auto w-full" disabled={disabled} onClick={() => void stopBed(b.id)}>
                        <Square className="size-4" />
                        {tr("Stop")}
                      </Button>
                    ) : (
                      <Button className="mt-auto w-full" disabled={disabled} onClick={() => void runBed(b.id)}>
                        <Droplets className="size-4" />
                        {tr("Water 10 min")}
                      </Button>
                    ))}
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
            <h2 className="text-lg font-bold tracking-tight">{tr("Soil moisture history")}</h2>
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
            {bedsWithProbes.map((b) => {
              const bedMarks: Mark[] = (runs.data?.items ?? [])
                .filter((ev) => ev.details.channel === b.key)
                .map((ev) => ({
                  ts: ev.ts,
                  label: ev.details.trigger ? tr(TRIGGERS[String(ev.details.trigger)] ?? String(ev.details.trigger)) : tr("Watering"),
                }));
              return (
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
                  marks={bedMarks}
                  marksLabel={msg("Waterings: {count}")}
                />
              );
            })}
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
