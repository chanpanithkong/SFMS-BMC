"use client";

import { ArrowLeft, CalendarClock, Egg, RotateCcw, Settings2, ToggleRight, Wrench } from "lucide-react";
import { useParams } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { ZoneCameras } from "@/components/cameras";
import { MetricChart, type Point } from "@/components/charts";
import { Empty, Load, OnlineBadge, Segmented } from "@/components/common";
import { BROODER_CUT_OFF, COOP_METRICS, CoopValue, Failsafes, useSensorName } from "@/components/farm";
import { MaintenanceDialog } from "@/components/hydro-dialogs";
import { PLACES } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { OutputRow } from "@/components/outputs";
import { PoultrySettingsDialog } from "@/components/poultry-settings";
import { Badge, Button, Card, PageHeader, PaginationBar, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { FAILSAFES, POULTRY_EVENTS, REASONS } from "@/lib/labels";
import type { Paged, PoultryZone, ZoneEvent } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const DAY = 86400000;
const RANGES = { "24h": [DAY, "5m", 15 * 60000], "7d": [7 * DAY, "1h", 2.5 * 3600000], "30d": [30 * DAY, "1h", 2.5 * 3600000] } as const;

export default function CoopPage() {
  const { id } = useParams<{ id: string }>();
  const zone = useApi<PoultryZone>(`/poultry/zones/${id}`, ["device.", "sensor."]);
  return <Load of={zone}>{(z) => <CoopView zone={z} reload={zone.reload} />}</Load>;
}

function CoopView({ zone, reload }: { zone: PoultryZone; reload: () => void }) {
  const { tr, pick, can } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const [dialog, setDialog] = useState<"settings" | "maintenance" | null>(null);
  const { node, settings: s } = zone;
  const setpoint = node?.state.setpoint ?? s.lamp_setpoint;
  const end = (Number(s.lights_on.slice(0, 2)) * 60 + Number(s.lights_on.slice(3)) + s.light_hours * 60) % 1440;
  const until = `${String(Math.floor(end / 60)).padStart(2, "0")}:${String(end % 60).padStart(2, "0")}`;

  return (
    <>
      <Link href="/poultry" className="mb-1 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary underline-offset-4 hover:underline">
        <ArrowLeft className="size-4" />
        {tr("All coops")}
      </Link>
      <PageHeader
        title={pick(zone)}
        icon={Egg}
        tone={PLACES.poultry.tone}
        action={
          <>
            {can("maintenance") && node && (
              <Button variant="outline" size="lg" disabled={!node.online || !connected} onClick={() => setDialog("maintenance")}>
                <Wrench className="size-4" />
                {tr("Maintenance mode")}
              </Button>
            )}
            {can("settings") && (
              <Button variant="outline" size="lg" onClick={() => setDialog("settings")}>
                <Settings2 className="size-4" />
                {tr("Settings")}
              </Button>
            )}
          </>
        }
      />
      {node ? (
        <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
          <OnlineBadge online={node.online} />
          <span className="text-muted-foreground">{tr("Last message: {time}", { time: format.seconds(node.last_seen_at) })}</span>
          {!zone.settings_applied && <Badge tone="amber">{tr("New settings are not yet confirmed by the device")}</Badge>}
          {(node.state.maintenance_sec ?? 0) > 0 && <Badge tone="amber">{tr("Maintenance mode")}</Badge>}
        </div>
      ) : (
        <p className="mb-4 rounded-xl border border-border bg-card p-5 text-sm">{tr("This zone has no device yet. An admin can register one under Devices.")}</p>
      )}
      <div className="mb-4 empty:hidden">
        <Failsafes zone={zone} />
      </div>

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {COOP_METRICS.map((m) => (
          <Card key={m} className="flex flex-col p-2">
            <CoopValue zone={zone} metric={m} large />
            <p className="px-3 py-2 text-xs text-muted-foreground empty:hidden">
              {m === "temperature" && tr("Fan on above {on} °C, off below {off} °C", { on: s.fan_on, off: s.fan_off })}
              {m === "brooder_temp" && tr("Target {value} °C", { value: setpoint })}
            </p>
          </Card>
        ))}
      </div>

      <ZoneCameras zoneId={zone.id} className="mb-5" />
      <div className="mb-5 grid items-start gap-5 lg:grid-cols-2">
        <Section title="Fan, heat lamp and lights" description="A manual command ends by itself. Then the automatic rules continue." icon={ToggleRight} flush>
          {zone.outputs.length ? (
            <ul className="divide-y divide-border/70">
              {zone.outputs.map((o) => (
                <OutputRow key={o.id} output={o} onChange={reload} />
              ))}
            </ul>
          ) : (
            <Empty text="No data" />
          )}
        </Section>
        <Section title="Programmes" icon={CalendarClock}>
          <dl className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-3 text-sm">
            <dt className="text-muted-foreground">{tr("Lights")}</dt>
            <dd>{s.light_hours === 0 ? tr("Always off") : s.light_hours === 24 ? tr("Always on") : tr("{from} to {to}, {hours} hours", { from: s.lights_on, to: until, hours: s.light_hours })}</dd>
            <dt className="text-muted-foreground">{tr("Heat lamp")}</dt>
            <dd>{tr("On at {on} °C, off at {off} °C", { on: setpoint - 1, off: setpoint + 1 })}</dd>
            <dt className="text-muted-foreground">{tr("Brooding programme")}</dt>
            <dd>
              {!s.brooding_enabled ? (
                tr("Off")
              ) : (
                <>
                  <p>{zone.flock_day !== null && zone.flock_day >= 1 ? tr("The flock is on day {day}", { day: zone.flock_day }) : tr("Starts on {date}", { date: format.date(`${s.brooding_start}T00:00:00+07:00`) })}</p>
                  <ul className="mt-1 text-muted-foreground tabular-nums">
                    {s.brooding_steps.map((step) => (
                      <li key={step.day}>{tr("From day {day}: {value} °C", { day: step.day, value: step.setpoint })}</li>
                    ))}
                  </ul>
                </>
              )}
            </dd>
            <dt className="text-muted-foreground">{tr("If the air sensor fails")}</dt>
            <dd>{s.fan_on_fault ? tr("The fan runs") : tr("The fan stays off")}</dd>
          </dl>
        </Section>
      </div>

      {node && <History zone={zone} nodeId={node.id} setpoint={setpoint} />}
      <Events zone={zone} />

      {dialog === "settings" && <PoultrySettingsDialog zone={zone} onClose={() => setDialog(null)} onDone={reload} />}
      {dialog === "maintenance" && node && (
        <MaintenanceDialog deviceId={node.id} name={`${pick(zone)} · ${pick(node)}`} active={(node.state.maintenance_sec ?? 0) > 0} onClose={() => setDialog(null)} onDone={reload} />
      )}
    </>
  );
}

function History({ zone, nodeId, setpoint }: { zone: PoultryZone; nodeId: string; setpoint: number }) {
  const { tr } = useAuth();
  const name = useSensorName(zone);
  const [range, setRange] = useState<keyof typeof RANGES>("24h");
  const [anchor, setAnchor] = useState(() => Date.now());
  const [length, interval, gap] = RANGES[range];
  const from = anchor - length;
  const readings = useApi<{ series: Record<string, Point[]> }>(
    `/devices/${nodeId}/readings?from=${new Date(from).toISOString()}&to=${new Date(anchor).toISOString()}&interval=${interval}&metric=${COOP_METRICS.join(",")}`
  );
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
            {COOP_METRICS.map((m) => (
              <MetricChart
                key={m}
                title={name(m)}
                unit={m === "humidity" ? "%" : "°C"}
                digits={m === "humidity" ? 0 : 1}
                points={d.series[m] ?? []}
                from={from}
                to={anchor}
                gapMs={gap}
                range={m === "brooder_temp" ? [setpoint - 1, setpoint + 1] : undefined}
                limit={m === "temperature" ? zone.settings.fan_on : m === "brooder_temp" ? BROODER_CUT_OFF : undefined}
              />
            ))}
          </div>
        )}
      </Load>
    </>
  );
}

function Events({ zone }: { zone: PoultryZone }) {
  const { tr } = useAuth();
  const format = useFormat();
  const [page, setPage] = useState(1);
  const size = 10;
  const events = useApi<Paged<ZoneEvent>>(`/poultry/zones/${zone.id}/events?page=${page}&page_size=${size}`, ["device.state"]);
  const describe = (e: ZoneEvent) => {
    const d = e.details;
    const parts: string[] = [];
    if (d.channel) parts.push(tr(FAILSAFES[String(d.channel)] ?? String(d.channel)));
    if (e.type === "setpoint") parts.push(tr("Day {day}: {value} °C", { day: String(d.day), value: String(d.to) }));
    else for (const key of ["result", "reason"]) if (d[key]) parts.push(tr(REASONS[String(d[key])] ?? String(d[key])));
    return parts.join(" · ");
  };
  return (
    <Section title="Records" description="Safety rules, maintenance, restarts and changed settings, with the time at which they happened." flush>
      <Load of={events}>
        {(d) =>
          d.items.length ? (
            <div className="px-4 pb-3 sm:px-5">
              <ul className="divide-y divide-border/70 text-sm">
                {d.items.map((e) => (
                  <li key={e.id} className="grid gap-x-4 gap-y-0.5 py-3 sm:grid-cols-[11rem_11rem_1fr]">
                    <span className="text-muted-foreground tabular-nums">{format.seconds(e.ts)}</span>
                    <span className="font-semibold">{tr(POULTRY_EVENTS[e.type] ?? e.type)}</span>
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
