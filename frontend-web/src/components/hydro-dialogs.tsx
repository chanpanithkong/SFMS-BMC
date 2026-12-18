"use client";

import { CheckCircle2, Loader2, TriangleAlert } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Confirm, Field, FormButtons, Segmented, useAction } from "@/components/common";
import { useLive } from "@/components/live";
import { Button, Input, Modal, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { LIQUIDS } from "@/lib/labels";
import type { Channel, HydroSettings, HydroZone } from "@/lib/types";

/** Duration commands always carry their own end, so the node returns to the programme by itself (FR-HYDRO-08). */
export function CirculationDialog({ zone, action, onClose, onDone }: { zone: HydroZone; action: "run" | "pause"; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { busy, run } = useAction();
  const [minutes, setMinutes] = useState("10");
  const max = action === "run" ? 60 : 30;
  const n = Number(minutes);
  return (
    <Confirm
      open
      title={action === "run" ? msg("Run the pump") : msg("Pause the pump")}
      action={action === "run" ? msg("Run now") : msg("Pause now")}
      busy={busy}
      disabled={!Number.isInteger(n) || n < 1 || n > max}
      onClose={onClose}
      onConfirm={async () => {
        if (await run(() => api(`/hydroponics/zones/${zone.id}/circulation/${action}`, "POST", { duration_sec: n * 60 }), tr("Done. {zone} has confirmed.", { zone: pick(zone) }))) onDone();
        onClose();
      }}
    >
      <p>
        {tr("Zone")}: <b>{pick(zone)}</b>
      </p>
      <Field label="Minutes" hint={action === "run" ? "1 to 60 minutes. Then the programme continues." : "1 to 30 minutes. Then the programme continues."}>
        <Input className="h-11" type="number" inputMode="numeric" min={1} max={max} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
      </Field>
      {action === "pause" && <p className="text-muted-foreground">{tr("The roots have little water during a pause. Keep it short.")}</p>}
    </Confirm>
  );
}

export function DoseDialog({ zone, onClose, onDone }: { zone: HydroZone; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { busy, run } = useAction();
  const [channel, setChannel] = useState<Channel>("ph_down");
  const [seconds, setSeconds] = useState("2");
  const [sure, setSure] = useState(false);
  const n = Number(seconds);
  return (
    <Confirm
      open
      title="Manual dose"
      action="Give dose"
      danger
      busy={busy}
      disabled={!sure || !Number.isInteger(n) || n < 1 || n > 10}
      onClose={onClose}
      onConfirm={async () => {
        const ok = await run(
          () => api(`/hydroponics/zones/${zone.id}/dose`, "POST", { channel, duration_sec: n, confirmed: true }),
          tr("Dosing {liquid} in {zone}.", { liquid: tr(LIQUIDS[channel]), zone: pick(zone) })
        );
        if (ok) onDone();
        onClose();
      }}
    >
      <Field label="Liquid">
        <Select
          value={channel}
          onChange={(e) => {
            setChannel(e.target.value as Channel);
            setSure(false);
          }}
        >
          {Object.entries(LIQUIDS).map(([k, v]) => (
            <option key={k} value={k}>
              {tr(v)}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Seconds" hint="1 to 10 seconds. The mixing time and the daily limit still apply.">
        <Input
          className="h-11"
          type="number"
          inputMode="numeric"
          min={1}
          max={10}
          value={seconds}
          onChange={(e) => {
            setSeconds(e.target.value);
            setSure(false);
          }}
        />
      </Field>
      <div className="rounded-lg border border-warning/30 bg-warning-soft px-3 py-1 text-warning">
        <Check label={tr("Yes, add {liquid} for {seconds} s to the tank of {zone}.", { liquid: tr(LIQUIDS[channel]), seconds, zone: pick(zone) })} checked={sure} onChange={setSure} />
      </div>
    </Confirm>
  );
}

const STEPS = {
  ph: [
    { point: "ph7", title: msg("Step 1: pH 7.0 buffer"), text: msg("Rinse the probe with clean water, put it in the pH 7.0 buffer and wait 2 minutes.") },
    { point: "ph4", title: msg("Step 2: pH 4.0 buffer"), text: msg("Rinse the probe again, put it in the pH 4.0 buffer and wait 2 minutes.") },
  ],
  ec: [
    { point: "dry", title: msg("Step 1: dry probe"), text: msg("Rinse the probe, dry it with a clean cloth and hold it in the air.") },
    { point: "standard", title: msg("Step 2: 1.413 mS/cm standard"), text: msg("Put the probe in the 1.413 mS/cm standard solution and wait 2 minutes.") },
  ],
};

/** Guided calibration. Every step names the zone (FR-HYDRO-13, FR-HYDRO-26). */
export function CalibrationDialog({ zone, onClose, onDone }: { zone: HydroZone; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const [probe, setProbe] = useState<"ph" | "ec">("ph");
  const [step, setStep] = useState(0);
  const current = STEPS[probe][step];
  return (
    <Modal open onClose={onClose} title="Calibrate probes" maxWidth="max-w-lg">
      <div className="space-y-4 text-sm">
        <p>
          {tr("Zone")}: <b>{pick(zone)}</b>
        </p>
        <Segmented
          label="Probe"
          value={probe}
          onChange={(p) => {
            setProbe(p);
            setStep(0);
          }}
          options={[
            ["ph", msg("pH probe")],
            ["ec", msg("EC probe")],
          ]}
        />
        {current && (zone.settings.auto_ph || zone.settings.auto_ec) && (
          <p className="flex gap-2 rounded-lg border border-warning/30 bg-warning-soft p-3 text-warning">
            <TriangleAlert className="size-5 shrink-0" />
            {tr("Automatic dosing is ON. Turn it off before you take a probe out of the tank, because the test liquid could start a wrong dose.")}
          </p>
        )}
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
                  if (await run(() => api(`/hydroponics/zones/${zone.id}/calibrate`, "POST", { probe, point: current.point }))) {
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
              {tr("Calibration saved on the device. Rinse the probe and put it back in the tank.")}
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

/** FR-ADMIN-14: the text must say that this mode does not isolate power. */
export function MaintenanceDialog({ deviceId, name, active, onClose, onDone }: { deviceId: string; name: string; active: boolean; onClose: () => void; onDone: () => void }) {
  const { tr } = useAuth();
  const { busy, run } = useAction();
  const [minutes, setMinutes] = useState("30");
  const n = active ? 0 : Number(minutes);
  return (
    <Confirm
      open
      title="Maintenance mode"
      action={active ? msg("End maintenance") : msg("Start maintenance")}
      busy={busy}
      disabled={!active && (!Number.isInteger(n) || n < 5 || n > 120)}
      onClose={onClose}
      onConfirm={async () => {
        if (await run(() => api(`/admin/devices/${deviceId}/maintenance`, "POST", { minutes: n }), active ? tr("Maintenance ended.") : tr("Maintenance started."))) onDone();
        onClose();
      }}
    >
      <p>
        {tr("Device")}: <b>{name}</b>
      </p>
      {!active && (
        <Field label="Minutes" hint="5 to 120 minutes. Then the device continues by itself.">
          <Input className="h-11" type="number" inputMode="numeric" min={5} max={120} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
        </Field>
      )}
      <div className="flex gap-3 rounded-lg border border-danger/30 bg-danger-soft p-3 text-danger">
        <TriangleAlert className="mt-0.5 size-5 shrink-0" />
        <p className="font-medium">
          {active
            ? tr("Pumps, fans and lamps can start at once. Make sure that nobody is working on the equipment.")
            : tr("This mode does not cut the power. Switch off the manual isolator before you touch any equipment.")}
        </p>
      </div>
    </Confirm>
  );
}

type NumberKey = { [K in keyof HydroSettings]: HydroSettings[K] extends number | null ? K : never }[keyof HydroSettings];

const GROUPS: { title: string; fields: [NumberKey, string, number, number, number][] }[] = [
  {
    title: msg("Targets and limits"),
    fields: [
      ["ph_min", msg("Lowest pH"), 4.5, 7.5, 0.1],
      ["ph_max", msg("Highest pH"), 4.5, 7.5, 0.1],
      ["ec_min", msg("Lowest EC (mS/cm)"), 0.5, 3, 0.1],
      ["ec_max", msg("Highest EC (mS/cm)"), 0.5, 3, 0.1],
      ["temp_warning", msg("Temperature warning (°C)"), 20, 40, 0.5],
      ["temp_critical", msg("Temperature critical (°C)"), 20, 40, 0.5],
    ],
  },
  {
    title: msg("Dosing"),
    fields: [
      ["pulse_sec", msg("Pulse (s)"), 1, 10, 1],
      ["lockout_min", msg("Mixing time after a dose (min)"), 5, 120, 1],
      ["ab_wait_sec", msg("Wait between nutrients A and B (s)"), 5, 300, 1],
      ["daily_limit_sec", msg("Daily limit per pump (s)"), 5, 300, 1],
      ["calibration_reminder_days", msg("Calibration reminder (days)"), 7, 180, 1],
    ],
  },
  {
    title: msg("Tank and backup battery"),
    fields: [
      ["tank_capacity_l", msg("Tank capacity (L)"), 0.1, 10000, 0.1],
      ["tank_depth_cm", msg("Water depth when full (cm)"), 0.1, 500, 0.1],
      ["sensor_gap_cm", msg("Sensor above full level (cm)"), 0, 200, 0.1],
      ["battery_low_v", msg("Low battery voltage (V)"), 3, 60, 0.1],
      ["topup_start_pct", msg("Top-up starts below (%)"), 20, 90, 1],
    ],
  },
];

export function SettingsDialog({ zone, onClose, onDone }: { zone: HydroZone; onClose: () => void; onDone: () => void }) {
  const { tr, pick, errorText } = useAuth();
  const { connected, notify } = useLive();
  const [form, setForm] = useState(zone.settings);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [night, setNight] = useState(zone.settings.night_on_min !== null);
  const interval = form.programme_mode === "interval";

  const numberField = ([key, label, min, max, step]: [NumberKey, string, number, number, number]) => (
    <Field key={key} label={label} hint={tr("{min} to {max}", { min, max })}>
      <Input
        className="h-11"
        type="number"
        inputMode="decimal"
        required
        min={min}
        max={max}
        step={step}
        value={form[key] ?? ""}
        onChange={(e) => setForm({ ...form, [key]: e.target.value === "" ? null : Number(e.target.value) })}
      />
    </Field>
  );

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (form.ph_min >= form.ph_max || form.ec_min >= form.ec_max || form.temp_warning >= form.temp_critical) {
      setError(tr("Each lowest value must be below its highest value."));
      return;
    }
    const wanted: HydroSettings = { ...form, night_on_min: night ? form.night_on_min ?? form.day_on_min : null, night_off_min: night ? form.night_off_min ?? form.day_off_min : null };
    const changes = Object.fromEntries(Object.entries(wanted).filter(([k, v]) => v !== zone.settings[k as keyof HydroSettings]));
    setBusy(true);
    try {
      await api(`/hydroponics/zones/${zone.id}/settings`, "PATCH", changes);
      notify(tr("Settings saved. The device confirms them when it is online."));
      onDone();
      onClose();
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title="Zone settings" maxWidth="max-w-3xl">
      <form onSubmit={submit} className="space-y-6 text-sm">
        <p>
          {tr("Zone")}: <b>{pick(zone)}</b>
        </p>
        <fieldset className="space-y-3">
          <legend className="mb-2 text-base font-semibold">{tr("Circulation")}</legend>
          <Segmented
            label="Programme"
            value={form.programme_mode}
            onChange={(programme_mode) => setForm({ ...form, programme_mode })}
            options={[
              ["continuous", msg("Always on")],
              ["interval", msg("On and off in turn")],
            ]}
          />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {interval && numberField(["day_on_min", msg("Day: on (min)"), 1, 60, 1])}
            {interval && numberField(["day_off_min", msg("Day: off (min)"), 1, 30, 1])}
            {numberField(["max_interruption_min", msg("Alert after a stop of (min)"), 5, 30, 1])}
          </div>
          {interval && (
            <>
              <Check
                label="Use other times at night"
                checked={night}
                onChange={(on) => {
                  setNight(on);
                  if (on) setForm({ ...form, night_on_min: form.night_on_min ?? form.day_on_min, night_off_min: form.night_off_min ?? form.day_off_min });
                }}
              />
              {night && (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {numberField(["night_on_min", msg("Night: on (min)"), 1, 60, 1])}
                  {numberField(["night_off_min", msg("Night: off (min)"), 1, 30, 1])}
                  <Field label="Day starts at">
                    <Input className="h-11" type="time" required value={form.day_start} onChange={(e) => setForm({ ...form, day_start: e.target.value })} />
                  </Field>
                  <Field label="Night starts at">
                    <Input className="h-11" type="time" required value={form.night_start} onChange={(e) => setForm({ ...form, night_start: e.target.value })} />
                  </Field>
                </div>
              )}
            </>
          )}
        </fieldset>
        {GROUPS.map((g) => (
          <fieldset key={g.title}>
            <legend className="mb-3 text-base font-semibold">{tr(g.title)}</legend>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{g.fields.map(numberField)}</div>
          </fieldset>
        ))}
        {error && (
          <p role="alert" className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-danger">
            {error}
          </p>
        )}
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
