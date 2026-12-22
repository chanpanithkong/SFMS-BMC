"use client";

import { CheckCircle2, ChevronRight, CloudRain, Droplets, Loader2, Plus, Settings2, Shrub, Square, Trash2, TriangleAlert } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Field, FormButtons, Minutes, OnlineBadge, useAction, useCountdown } from "@/components/common";
import { Bubble, PLACES } from "@/components/kit";
import { useLive } from "@/components/live";
import { Badge, Button, Card, Input, Modal, Select, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link } from "@/i18n/routing";
import { api } from "@/lib/api";
import { BED_MODES, BED_STATES, DAYS, TRIGGERS } from "@/lib/labels";
import type { Bed, BedSettings, IrrigationSettings, IrrigationZone, StartTime } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const ACTIVE = new Set(["queued", "opening", "watering", "closing", "soaking"]);

/** Water source, tank and rain of a zone, as short badges. */
export function GardenStatus({ zone }: { zone: IrrigationZone }) {
  const { tr } = useAuth();
  const format = useFormat();
  const s = zone.status;
  const source = s.source ?? zone.settings.source;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {zone.node && <OnlineBadge online={zone.node.online} />}
      <Badge tone="blue">{source === "pump" ? tr("Water from the pump") : tr("Water from the mains")}</Badge>
      {source === "pump" && s.tank === "low" && (
        <Badge tone="rose" dot>
          {tr("Tank water low: no watering")}
        </Badge>
      )}
      {s.pump && <Badge tone="emerald" dot>{tr("Pump running")}</Badge>}
      {!zone.parts.some((p) => p.type === "flow" && p.is_enabled) ? (
        <Badge>{tr("No flow sensor: a dry pipe is not detected")}</Badge>
      ) : s.leak ? (
        <Badge tone="rose" dot>
          {tr("Water leak: flow with all valves closed")}
        </Badge>
      ) : s.flow ? (
        <Badge tone="emerald">{tr("Water flowing")}</Badge>
      ) : (
        s.flow === false && zone.beds.some((b) => b.state === "watering") && <Badge tone="amber">{tr("No water flow")}</Badge>
      )}
      {s.rain && (
        <Badge tone="indigo">
          <CloudRain className="size-3.5" />
          {tr("Raining")}
        </Badge>
      )}
      {!s.rain && (s.rain_hold_sec ?? 0) > 0 && <Badge tone="indigo">{tr("Waiting after rain: {time}", { time: format.duration(s.rain_hold_sec ?? 0) })}</Badge>}
      {zone.node && (zone.node.state.maintenance_sec ?? 0) > 0 && <Badge tone="amber">{tr("Maintenance mode")}</Badge>}
      {zone.node && zone.node.state.time_valid === false && <Badge tone="amber">{tr("No valid time: timed watering waits")}</Badge>}
    </div>
  );
}

/** Soil moisture as a bar with the start and stop levels of the bed. */
function Moisture({ bed }: { bed: Bed }) {
  const { tr } = useAuth();
  if (!bed.probe) return <span className="text-muted-foreground">{tr("No probe")}</span>;
  if (bed.moisture_fault || bed.moisture === null) return <Badge tone="rose">{tr("Probe fault")}</Badge>;
  const s = bed.settings;
  const value = Math.max(0, Math.min(100, bed.moisture));
  return (
    <div className="grid min-w-0 gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-medium text-muted-foreground">{tr("Soil moisture")}</span>
        <span className={cn("text-lg font-bold tabular-nums", value < s.start_pct && "text-warning")}>{value.toFixed(0)} %</span>
      </div>
      <div className="relative h-3 overflow-hidden rounded-full bg-foreground/[0.09]" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value)} aria-label={tr("Soil moisture")}>
        <div className={cn("h-full rounded-full transition-[width] duration-500", value < s.start_pct ? "bg-warning" : "bg-irrigation")} style={{ width: `${value}%` }} />
        {s.mode !== "timer" && (
          <>
            <span className="absolute inset-y-0 w-0.5 bg-card ring-1 ring-foreground/50" style={{ left: `${s.start_pct}%` }} />
            <span className="absolute inset-y-0 w-0.5 bg-card ring-1 ring-foreground/50" style={{ left: `${s.stop_pct}%` }} />
          </>
        )}
      </div>
      {s.mode !== "timer" && <p className="text-xs text-muted-foreground">{tr("Waters below {start} %, stops at {stop} %", { start: s.start_pct, stop: s.stop_pct })}</p>}
    </div>
  );
}

function BedStateBadge({ bed, since }: { bed: Bed; since?: string }) {
  const { tr } = useAuth();
  const format = useFormat();
  const left = useCountdown(bed.state === "watering" || bed.state === "soaking" ? bed.remaining_sec : null, since);
  const state = bed.state ?? "idle";
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      <Badge tone={state === "watering" ? "emerald" : state === "idle" ? "slate" : "blue"} dot={state === "watering"}>
        {tr(BED_STATES[state] ?? state)}
      </Badge>
      {left > 0 && <span className="text-xs tabular-nums text-muted-foreground">{tr("{time} left", { time: format.duration(left) })}</span>}
      {ACTIVE.has(state) && bed.trigger && <span className="text-xs text-muted-foreground">{tr(TRIGGERS[bed.trigger] ?? bed.trigger)}</span>}
    </span>
  );
}

/** One bed: state, moisture, water used today, next start and its buttons (FR-IRR-43). */
export function BedCard({ zone, bed, onChange, compact = false }: { zone: IrrigationZone; bed: Bed; onChange: () => void; compact?: boolean }) {
  const { tr, pick, can } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const [dialog, setDialog] = useState<"run" | "settings" | "calibrate" | null>(null);
  const online = !!zone.node?.online && connected;
  const active = ACTIVE.has(bed.state ?? "idle");
  const used = Math.round((bed.used_sec ?? 0) / 60);
  return (
    <li className={cn("flex min-w-0 flex-col gap-4 rounded-xl border p-4", bed.state === "watering" ? "border-irrigation/60 bg-irrigation/[0.07]" : "border-border/60 bg-foreground/[0.025]", !compact && "sm:p-5")}>
      <div className="flex items-start gap-3">
        <Bubble icon={Shrub} tone={bed.state === "watering" ? "bg-irrigation text-card" : PLACES.irrigation.tone} />
        <div className="min-w-0 flex-1">
          <p className="break-words text-sm font-bold">{pick(bed)}</p>
          <p className="text-xs text-muted-foreground">
            {tr(BED_MODES[bed.settings.mode])}
            {!bed.is_enabled && ` · ${tr("Disabled")}`}
          </p>
          <div className="mt-2">
            <BedStateBadge bed={bed} since={zone.node?.state.ts} />
          </div>
        </div>
      </div>
      <Moisture bed={bed} />
      {!compact && (
        <div className="grid gap-0.5 text-xs text-muted-foreground tabular-nums">
          <p>{tr("Today {used} of {limit} min", { used, limit: bed.settings.daily_limit_min })}</p>
          {bed.next[0] && <p>{tr("Next {time}", { time: format.time(bed.next[0]) })}</p>}
          {bed.probe && <p>{bed.probe.calibrated_at ? tr("Calibrated {date}", { date: format.date(bed.probe.calibrated_at) }) : tr("Not calibrated yet")}</p>}
        </div>
      )}
      {!compact && (
        <div className="mt-auto flex flex-wrap gap-2">
          {can("control") &&
            (active ? (
              <Button variant="danger" size="lg" className="flex-1" disabled={busy || !online} onClick={() => run(() => api(`/irrigation/zones/${zone.id}/beds/${bed.id}/stop`, "POST"), tr("Watering stopped.")).then(onChange)}>
                {busy ? <Loader2 className="size-4 animate-spin" /> : <Square className="size-4" />}
                {tr("Stop")}
              </Button>
            ) : (
              <Button size="lg" className="flex-1 whitespace-nowrap" disabled={!online || !bed.is_enabled} onClick={() => setDialog("run")}>
                <Droplets className="size-4" />
                {tr("Water now")}
              </Button>
            ))}
          {can("settings") && (
            <Button variant="outline" size="lg" aria-label={tr("Settings of {name}", { name: pick(bed) })} onClick={() => setDialog("settings")}>
              <Settings2 className="size-4" />
            </Button>
          )}
          {can("calibrate") && bed.probe && (
            <Button variant="outline" size="lg" disabled={!online} onClick={() => setDialog("calibrate")}>
              {tr("Calibrate")}
            </Button>
          )}
        </div>
      )}
      {dialog === "run" && <RunDialog zone={zone} bed={bed} onClose={() => setDialog(null)} onDone={onChange} />}
      {dialog === "settings" && <BedSettingsDialog zone={zone} bed={bed} onClose={() => setDialog(null)} onDone={onChange} />}
      {dialog === "calibrate" && <ProbeDialog zone={zone} bed={bed} onClose={() => setDialog(null)} onDone={onChange} />}
    </li>
  );
}

export const BEDS = "mt-4 grid grid-cols-[repeat(auto-fill,minmax(min(100%,17rem),1fr))] gap-3";

/** Summary of an irrigation zone for the dashboard and the list page. */
export function GardenCard({ zone, onChange }: { zone: IrrigationZone; onChange: () => void }) {
  const { tr, pick } = useAuth();
  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href={`/irrigation/${zone.id}`} className="group flex min-h-11 min-w-0 items-center gap-3.5 rounded-lg text-base font-bold">
          <Bubble icon={Droplets} tone={PLACES.irrigation.tone} />
          <span className="min-w-0 break-words underline-offset-4 group-hover:underline">{pick(zone)}</span>
          <ChevronRight aria-hidden className="-ml-2 size-5 shrink-0 text-muted-foreground" />
        </Link>
        <GardenStatus zone={zone} />
      </div>
      {zone.beds.length ? (
        <ul className={BEDS}>
          {zone.beds.map((b) => (
            <BedCard key={b.id} zone={zone} bed={b} onChange={onChange} compact />
          ))}
        </ul>
      ) : (
        <Empty text="No beds yet. An admin adds bed valves under Devices." />
      )}
    </Card>
  );
}

function RunDialog({ zone, bed, onClose, onDone }: { zone: IrrigationZone; bed: Bed; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const limit = Math.min(60, bed.settings.run_limit_min);
  const [minutes, setMinutes] = useState(String(Math.min(10, limit)));
  const value = Number(minutes);
  const valid = Number.isInteger(value) && value >= 1 && value <= 60;
  return (
    <Modal open onClose={onClose} title="Water now" maxWidth="max-w-md">
      <form
        className="space-y-4 text-sm"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await run(() => api(`/irrigation/zones/${zone.id}/beds/${bed.id}/run`, "POST", { duration_sec: value * 60 }), tr("Watering starts."))) {
            onDone();
            onClose();
          }
        }}
      >
        <p>
          {tr("Bed")}: <b>{pick(bed)}</b>
        </p>
        <Minutes label="Minutes" hint={tr("1 to 60. The device stops at the run limit of this bed: {limit} min.", { limit: bed.settings.run_limit_min })} max={60} value={minutes} onChange={setMinutes} />
        {zone.status.source === "pump" && <p className="text-muted-foreground">{tr("With a pump, one bed waters at a time. Other beds wait their turn.")}</p>}
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !connected || !valid}>
            {busy && <Loader2 className="size-4 animate-spin" />}
            {tr("Start")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}

function ErrorBox({ text }: { text: string }) {
  return text ? (
    <p role="alert" className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-danger">
      {text}
    </p>
  ) : null;
}

const detailText = (err: unknown): string[] =>
  Object.values((err as { details?: Record<string, unknown> | null }).details ?? {}).map((d) =>
    typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => (x as { msg?: string }).msg ?? "").join(" ") : ""
  );

/** How one bed is watered (FR-IRR-24, FR-IRR-31, FR-IRR-33 to FR-IRR-35). */
export function BedSettingsDialog({ zone, bed, onClose, onDone }: { zone: IrrigationZone; bed: Bed; onClose: () => void; onDone: () => void }) {
  const { tr, pick, errorText } = useAuth();
  const { connected, notify } = useLive();
  const [form, setForm] = useState<BedSettings>(bed.settings);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (patch: Partial<BedSettings>) => setForm({ ...form, ...patch });
  const taken = new Set(zone.beds.filter((b) => b.id !== bed.id).map((b) => b.settings.probe));
  const probes = zone.parts.filter((p) => p.type === "moisture" && p.is_enabled);
  const usesProbe = form.mode !== "timer";
  const usesClock = form.mode !== "moisture";
  const time = (i: number, patch: Partial<StartTime>) => set({ times: form.times.map((t, n) => (n === i ? { ...t, ...patch } : t)) });

  const number = (key: keyof BedSettings, label: string, min: number, max: number, hint?: string) => (
    <Field label={label} hint={hint ?? tr("{min} to {max}", { min, max })}>
      <Input
        className="h-11"
        type="number"
        inputMode="numeric"
        required
        min={min}
        max={max}
        value={Number.isNaN(form[key] as number) ? "" : (form[key] as number)}
        onChange={(e) => set({ [key]: e.target.value === "" ? NaN : Number(e.target.value) } as Partial<BedSettings>)}
      />
    </Field>
  );

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (form.daily_limit_min < form.run_limit_min) return setError(tr("The daily limit must be at least the run limit."));
    if (usesProbe && !form.probe) return setError(tr("Choose the moisture probe of this bed."));
    if (usesProbe && form.stop_pct < form.start_pct + 5) return setError(tr("Stop at least 5 % above the start level."));
    if (usesClock && form.times.some((t) => !t.days.length)) return setError(tr("Choose at least one day for each start time."));
    setBusy(true);
    try {
      await api(`/irrigation/zones/${zone.id}/settings`, "PATCH", { beds: { [bed.id]: { ...form, probe: usesProbe || form.probe ? form.probe : null } } });
      notify(tr("Settings saved. The device confirms them when it is online."));
      onDone();
      onClose();
    } catch (err) {
      setError([errorText(err), ...detailText(err)].filter(Boolean).join(" · "));
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title="Bed settings" maxWidth="max-w-3xl">
      <form onSubmit={submit} className="space-y-6 text-sm">
        <p>
          {tr("Bed")}: <b>{pick(bed)}</b>
        </p>
        <fieldset>
          <legend className="mb-3 text-base font-semibold">{tr("When to water")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Way of watering">
              <Select value={form.mode} onChange={(e) => set({ mode: e.target.value as BedSettings["mode"] })}>
                {Object.entries(BED_MODES).map(([k, v]) => (
                  <option key={k} value={k}>
                    {tr(v)}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Moisture probe" hint="Each probe belongs to one bed.">
              <Select value={form.probe ?? ""} onChange={(e) => set({ probe: e.target.value || null })}>
                <option value="">{tr("None")}</option>
                {probes.map((p) => (
                  <option key={p.id} value={p.key} disabled={taken.has(p.key)}>
                    {pick(p)}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
        </fieldset>
        {usesClock && (
          <fieldset>
            <legend className="mb-1 text-base font-semibold">{tr("Start times")}</legend>
            <p className="mb-3 text-muted-foreground">{form.mode === "moisture_timer" ? tr("Used only while the moisture probe is faulty. Up to 4 start times.") : tr("Up to 4 start times.")}</p>
            <div className="space-y-3">
              {form.times.map((t, i) => (
                <div key={i} className="space-y-2 rounded-lg border border-border bg-muted/40 p-3">
                  <div className="grid grid-cols-[1fr_1fr_auto] items-end gap-3">
                    <Field label="Time">
                      <Input className="h-11" type="time" required value={t.at} onChange={(e) => time(i, { at: e.target.value })} />
                    </Field>
                    <Field label="Minutes">
                      <Input className="h-11" type="number" inputMode="numeric" required min={1} max={120} value={t.minutes || ""} onChange={(e) => time(i, { minutes: Number(e.target.value) })} />
                    </Field>
                    <Button type="button" variant="outline" size="lg" aria-label={tr("Remove start time {n}", { n: i + 1 })} onClick={() => set({ times: form.times.filter((_, n) => n !== i) })}>
                      <Trash2 className="size-4" />
                    </Button>
                  </div>
                  <div className="flex flex-wrap gap-1.5" role="group" aria-label={tr("Days")}>
                    {DAYS.map((name, d) => {
                      const on = t.days.includes(d + 1);
                      return (
                        <button
                          key={name}
                          type="button"
                          aria-pressed={on}
                          onClick={() => time(i, { days: on ? t.days.filter((x) => x !== d + 1) : [...t.days, d + 1].sort() })}
                          className={cn("min-h-11 min-w-11 cursor-pointer rounded-lg border px-2.5 font-medium", on ? "border-primary bg-primary text-primary-foreground" : "border-input bg-background text-muted-foreground")}
                        >
                          {tr(name)}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
              {form.times.length < 4 && (
                <Button type="button" variant="outline" size="lg" onClick={() => set({ times: [...form.times, { at: "06:00", days: [1, 2, 3, 4, 5, 6, 7], minutes: Math.min(15, form.run_limit_min) }] })}>
                  <Plus className="size-4" />
                  {tr("Add a start time")}
                </Button>
              )}
            </div>
          </fieldset>
        )}
        {usesProbe && (
          <fieldset>
            <legend className="mb-3 text-base font-semibold">{tr("Soil moisture")}</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              {number("start_pct", msg("Start below (%)"), 10, 80)}
              {number("stop_pct", msg("Stop at (%)"), 15, 95)}
              {number("rest_min", msg("Rest after a run (minutes)"), 30, 1440)}
              <Field label="Allowed from">
                <Input className="h-11" type="time" required value={form.from} onChange={(e) => set({ from: e.target.value })} />
              </Field>
              <Field label="Allowed until">
                <Input className="h-11" type="time" required value={form.to} onChange={(e) => set({ to: e.target.value })} />
              </Field>
            </div>
          </fieldset>
        )}
        <fieldset>
          <legend className="mb-3 text-base font-semibold">{tr("Limits")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {number("run_limit_min", msg("Longest run (minutes)"), 1, 120)}
            {number("daily_limit_min", msg("Most per day (minutes)"), 1, 240)}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-1 text-base font-semibold">{tr("Cycle and soak")}</legend>
          <p className="mb-3 text-muted-foreground">{tr("For heavy soil: water in short parts with pauses, so that the water sinks in. 0 means one run without pauses.")}</p>
          <div className="grid gap-4 sm:grid-cols-2">
            {number("cycle_on_min", msg("Water for (minutes)"), 0, 30)}
            {form.cycle_on_min > 0 && number("cycle_off_min", msg("Then pause (minutes)"), 1, 60)}
          </div>
        </fieldset>
        <ErrorBox text={error} />
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !connected}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}

/** Water source of the zone (FR-IRR-23). */
export function ZoneSettingsDialog({ zone, onClose, onDone }: { zone: IrrigationZone; onClose: () => void; onDone: () => void }) {
  const { tr, pick, errorText } = useAuth();
  const { connected, notify } = useLive();
  const [form, setForm] = useState<IrrigationSettings>(zone.settings);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const running = zone.beds.some((b) => ACTIVE.has(b.state ?? "idle"));
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api(`/irrigation/zones/${zone.id}/settings`, "PATCH", { ...form, beds_at_once: form.source === "pump" ? 1 : form.beds_at_once });
      notify(tr("Settings saved. The device confirms them when it is online."));
      onDone();
      onClose();
    } catch (err) {
      setError([errorText(err), ...detailText(err)].filter(Boolean).join(" · "));
      setBusy(false);
    }
  };
  return (
    <Modal open onClose={onClose} title="Water source" maxWidth="max-w-xl">
      <form onSubmit={submit} className="space-y-5 text-sm">
        <p>
          {tr("Zone")}: <b>{pick(zone)}</b>
        </p>
        <Field label="The water comes from" hint="A pump needs a tank float switch, so that it never runs dry.">
          <Select value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value as IrrigationSettings["source"] })}>
            <option value="mains">{tr("Mains or a high tank")}</option>
            <option value="pump">{tr("A pump from a tank or well")}</option>
          </Select>
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          {form.source === "mains" && (
            <Field label="Beds at the same time" hint={tr("{min} to {max}", { min: 1, max: 4 })}>
              <Input className="h-11" type="number" inputMode="numeric" required min={1} max={4} value={form.beds_at_once} onChange={(e) => setForm({ ...form, beds_at_once: Number(e.target.value) })} />
            </Field>
          )}
          <Field label="Wait after rain (hours)" hint="0 to 48. Only with a rain sensor.">
            <Input className="h-11" type="number" inputMode="numeric" required min={0} max={48} value={form.rain_hold_h} onChange={(e) => setForm({ ...form, rain_hold_h: Number(e.target.value) })} />
          </Field>
        </div>
        {running && form.source !== zone.settings.source && (
          <p className="flex gap-2 rounded-lg border border-warning/20 bg-warning-soft p-3 text-warning">
            <TriangleAlert className="size-5 shrink-0" />
            {tr("A new water source stops the beds that are watering now.")}
          </p>
        )}
        <ErrorBox text={error} />
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !connected}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}

const PROBE_STEPS = [
  { point: "dry", title: msg("Step 1: in dry air"), text: msg("Pull the probe out of the soil, wipe it dry and hold it in the air.") },
  { point: "wet", title: msg("Step 2: in water"), text: msg("Put the probe in a glass of water up to the line, without wetting the electronics.") },
] as const;

/** Two-point calibration of the moisture probe of a bed (FR-IRR-37). */
function ProbeDialog({ zone, bed, onClose, onDone }: { zone: IrrigationZone; bed: Bed; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const [step, setStep] = useState(0);
  const current = PROBE_STEPS[step];
  return (
    <Modal open onClose={onClose} title="Calibrate the moisture probe" maxWidth="max-w-lg">
      <div className="space-y-4 text-sm">
        <p>
          {tr("Bed")}: <b>{pick(bed)}</b>
        </p>
        {current ? (
          <>
            <div className="rounded-lg border border-border bg-muted/40 p-4">
              <p className="font-semibold">{tr(current.title)}</p>
              <p className="mt-1">{tr(current.text)}</p>
            </div>
            <FormButtons>
              <Button variant="outline" size="lg" onClick={onClose}>
                {tr("Cancel")}
              </Button>
              <Button
                size="lg"
                disabled={busy || !connected}
                onClick={async () => {
                  if (await run(() => api(`/irrigation/zones/${zone.id}/beds/${bed.id}/calibrate`, "POST", { point: current.point }))) {
                    setStep(step + 1);
                    if (step === 1) onDone();
                  }
                }}
              >
                {busy && <Loader2 className="size-4 animate-spin" />}
                {tr("Measure now")}
              </Button>
            </FormButtons>
          </>
        ) : (
          <>
            <p className="flex items-center gap-2 font-medium text-success">
              <CheckCircle2 className="size-5 shrink-0" />
              {tr("Calibration saved on the device. Put the probe back in the soil.")}
            </p>
            <FormButtons>
              <Button size="lg" onClick={onClose}>
                {tr("Close")}
              </Button>
            </FormButtons>
          </>
        )}
      </div>
    </Modal>
  );
}

/** Stop every bed at once (FR-IRR-42). */
export function StopAllButton({ zone, onDone }: { zone: IrrigationZone; onDone: () => void }) {
  const { tr } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  return (
    <Button variant="danger" size="lg" disabled={busy || !connected || !zone.node?.online} onClick={() => run(() => api(`/irrigation/zones/${zone.id}/stop-all`, "POST"), tr("All watering stopped.")).then(onDone)}>
      {busy ? <Loader2 className="size-4 animate-spin" /> : <Square className="size-4" />}
      {tr("Stop all")}
    </Button>
  );
}
