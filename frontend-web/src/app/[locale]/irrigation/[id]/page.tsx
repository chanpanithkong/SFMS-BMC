"use client";

import { ArrowLeft, Droplets, RotateCcw, Settings2, Shrub, Wrench } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { ZoneCameras } from "@/components/cameras";
import { MetricChart, type Mark, type Point } from "@/components/charts";
import { Empty, Load, Segmented } from "@/components/common";
import { MaintenanceDialog } from "@/components/hydro-dialogs";
import { BedCard, BEDS, GardenStatus, StopAllButton, ZoneSettingsDialog } from "@/components/irrigation";
import { PLACES } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, PageHeader, PaginationBar, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { IRRIGATION_EVENTS, REASONS, TRIGGERS } from "@/lib/labels";
import type { IrrigationZone, Paged, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const DAY = 86400000;
const RANGES = { "24h": [DAY, "5m", 15 * 60000], "7d": [7 * DAY, "1h", 2.5 * 3600000], "30d": [30 * DAY, "1h", 2.5 * 3600000] } as const;

export default function GardenPage() {
  const { id } = useParams<{ id: string }>();
  const zone = useApi<IrrigationZone>(`/irrigation/zones/${id}`, ["device.", "sensor.", "irrigation."]);
  return <Load of={zone}>{(z) => <GardenView zone={z} reload={zone.reload} />}</Load>;
}

function GardenView({ zone, reload }: { zone: IrrigationZone; reload: () => void }) {
  const { tr, pick, can } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const [dialog, setDialog] = useState<"settings" | "maintenance" | null>(null);
  const { node } = zone;
  return (
    <>
      <Link href="/irrigation" className="mb-1 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary underline-offset-4 hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All gardens")}
      </Link>
      <PageHeader
        title={pick(zone)}
        icon={Droplets}
        tone={PLACES.irrigation.tone}
        action={
          <>
            {can("control") && node && <StopAllButton zone={zone} onDone={reload} />}
            {can("maintenance") && node && (
              <Button variant="outline" size="lg" disabled={!node.online || !connected} onClick={() => setDialog("maintenance")}>
                <Wrench className="size-4" />
                {tr("Maintenance mode")}
              </Button>
            )}
            {can("settings") && (
              <Button variant="outline" size="lg" onClick={() => setDialog("settings")}>
                <Settings2 className="size-4" />
                {tr("Water source")}
              </Button>
            )}
          </>
        }
      />
      {node ? (
        <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
          <GardenStatus zone={zone} />
          <span className="text-muted-foreground">{tr("Last message: {time}", { time: format.seconds(node.last_seen_at) })}</span>
          {!zone.settings_applied && <Badge tone="amber">{tr("New settings are not yet confirmed by the device")}</Badge>}
        </div>
      ) : (
        <p className="mb-4 rounded-xl border border-border bg-card p-5 text-sm">{tr("This zone has no device yet. An admin can register one under Devices.")}</p>
      )}

      <ZoneCameras zoneId={zone.id} className="mb-5" />
      <Section title="Beds" description="Water now runs for the minutes you choose. The device stops at the run and daily limits of each bed." icon={Shrub} className="mb-5">
        {zone.beds.length ? (
          <ul className={BEDS}>
            {zone.beds.map((b) => (
              <BedCard key={b.id} zone={zone} bed={b} onChange={reload} />
            ))}
          </ul>
        ) : (
          <Empty text="No beds yet. An admin adds bed valves under Devices." />
        )}
      </Section>

      {node && zone.beds.some((b) => b.probe) && <History zone={zone} nodeId={node.id} />}
      <Events zone={zone} />

      {dialog === "settings" && <ZoneSettingsDialog zone={zone} onClose={() => setDialog(null)} onDone={reload} />}
      {dialog === "maintenance" && node && (
        <MaintenanceDialog deviceId={node.id} name={`${pick(zone)} · ${pick(node)}`} active={(node.state.maintenance_sec ?? 0) > 0} onClose={() => setDialog(null)} onDone={reload} />
      )}
    </>
  );
}

/** Every watering of the period: the API gives at most 100 records at a time. */
function useRuns(zoneId: string, from: number, to: number) {
  const [runs, setRuns] = useState<ZoneEvent[]>([]);
  useEffect(() => {
    let current = true;
    const period = `from=${new Date(from).toISOString()}&to=${new Date(to).toISOString()}`;
    (async () => {
      const found: ZoneEvent[] = [];
      for (let page = 1; ; page++) {
        const part = await api<Paged<ZoneEvent>>(`/irrigation/zones/${zoneId}/events?type=irrigation&page=${page}&page_size=100&${period}`);
        found.push(...part.items);
        if (!part.items.length || found.length >= part.total) break;
      }
      if (current) setRuns(found.filter((e) => Number(e.details.minutes) > 0)); // a skipped start gave no water
    })().catch(() => current && setRuns([]));
    return () => {
      current = false;
    };
  }, [zoneId, from, to]);
  return runs;
}

function History({ zone, nodeId }: { zone: IrrigationZone; nodeId: string }) {
  const { tr, pick } = useAuth();
  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;
  const beds = zone.beds.filter((b) => b.probe);
  const readings = useApi<{ series: Record<string, Point[]> }>(
    `/devices/${nodeId}/readings?from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}&interval=${interval}&metric=${beds.map((b) => b.probe!.key).join(",")}`
  );
  const runs = useRuns(zone.id, from, anchor);
  const marks = (key: string): Mark[] =>
    runs
      .filter((e) => e.details.channel === key)
      .map((e) => ({ ts: e.ts, label: `${tr(TRIGGERS[String(e.details.trigger)] ?? String(e.details.trigger))} · ${tr("{n} min", { n: Number(e.details.minutes).toFixed(1) })}` }));
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-bold tracking-tight">{tr("Soil moisture history")}</h2>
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
            {beds.map((b) => (
              <MetricChart
                key={b.id}
                title={pick(b)}
                unit="%"
                digits={0}
                points={d.series[b.probe!.key] ?? []}
                from={from}
                to={anchor}
                gapMs={gap}
                marks={marks(b.key)}
                marksLabel={msg("Waterings: {count}")}
                range={b.settings.mode !== "timer" ? [b.settings.start_pct, b.settings.stop_pct] : undefined}
              />
            ))}
          </div>
        )}
      </Load>
    </>
  );
}

function Events({ zone }: { zone: IrrigationZone }) {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const [page, setPage] = useState(1);
  const size = 10;
  const events = useApi<Paged<ZoneEvent>>(`/irrigation/zones/${zone.id}/events?page=${page}&page_size=${size}`, ["device.state", "irrigation."]);
  const bedName = (key: unknown) => {
    const bed = zone.beds.find((b) => b.key === key);
    return bed ? pick(bed) : String(key);
  };
  const describe = (e: ZoneEvent) => {
    const d = e.details;
    const parts: string[] = [];
    if (e.type === "irrigation") {
      parts.push(bedName(d.channel));
      if (d.trigger) parts.push(tr(TRIGGERS[String(d.trigger)] ?? String(d.trigger)));
      if (typeof d.minutes === "number" && d.minutes > 0) parts.push(tr("{n} min", { n: Number(d.minutes).toFixed(1) }));
      if (typeof d.moisture_before === "number" && typeof d.moisture_after === "number")
        parts.push(tr("Moisture {before} → {after} %", { before: Math.round(d.moisture_before), after: Math.round(d.moisture_after) }));
    }
    for (const key of ["result", "reason"]) if (d[key]) parts.push(tr(REASONS[String(d[key])] ?? String(d[key])));
    return parts.join(" · ");
  };
  return (
    <Section title="Records" description="Every watering with its reason and result, and maintenance, restarts and changed settings." flush>
      <Load of={events}>
        {(d) =>
          d.items.length ? (
            <div className="px-4 pb-3 sm:px-5">
              <ul className="divide-y divide-border/70 text-sm">
                {d.items.map((e) => (
                  <li key={e.id} className="grid gap-x-4 gap-y-0.5 py-3 sm:grid-cols-[11rem_9rem_1fr]">
                    <span className="text-muted-foreground tabular-nums">{format.seconds(e.ts)}</span>
                    <span className="font-semibold">{tr(IRRIGATION_EVENTS[e.type] ?? e.type)}</span>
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
