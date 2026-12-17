"use client";

import { Plus, Trash2 } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Field, FormButtons } from "@/components/common";
import { useLive } from "@/components/live";
import { Button, Input, Modal, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import type { PoultrySettings, PoultryZone } from "@/lib/types";

type NumberKey = "fan_on" | "fan_off" | "lamp_setpoint" | "light_hours";

export function PoultrySettingsDialog({ zone, onClose, onDone }: { zone: PoultryZone; onClose: () => void; onDone: () => void }) {
  const { tr, pick, errorText } = useAuth();
  const { connected, notify } = useLive();
  const [form, setForm] = useState<PoultrySettings>(zone.settings);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const probes = [...new Set([...(zone.node?.state.probes ?? []), zone.settings.brooder_probe, zone.settings.water_probe].filter((p): p is string => !!p))];

  const numberField = (key: NumberKey, label: string, min: number, max: number) => (
    <Field label={label} hint={tr("{min} to {max}", { min, max })}>
      <Input
        className="h-11"
        type="number"
        inputMode="decimal"
        required
        min={min}
        max={max}
        step={0.5}
        value={Number.isNaN(form[key]) ? "" : form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value === "" ? NaN : Number(e.target.value) })}
      />
    </Field>
  );
  const probeField = (key: "brooder_probe" | "water_probe", label: string) => (
    <Field label={label} hint="The address is reported by the device. Warm one probe in your hand to see which one it is.">
      <Select value={form[key] ?? ""} onChange={(e) => setForm({ ...form, [key]: e.target.value || null })}>
        <option value="">{tr("Choose automatically")}</option>
        {probes.map((p) => (
          <option key={p} value={p}>
            {p}
          </option>
        ))}
      </Select>
    </Field>
  );
  const step = (index: number, patch: Partial<PoultrySettings["brooding_steps"][number]>) =>
    setForm({ ...form, brooding_steps: form.brooding_steps.map((s, i) => (i === index ? { ...s, ...patch } : s)) });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (form.fan_off > form.fan_on - 0.5) return setError(tr("The fan must switch off at least 0.5 °C below the temperature where it switches on."));
    if (form.brooder_probe && form.brooder_probe === form.water_probe) return setError(tr("Choose two different probes."));
    if (form.brooding_enabled && (!form.brooding_start || !form.brooding_steps.length)) return setError(tr("The brooding programme needs a start date and at least one step."));
    if (new Set(form.brooding_steps.map((s) => s.day)).size !== form.brooding_steps.length) return setError(tr("Use each day only once."));
    setBusy(true);
    try {
      await api(`/poultry/zones/${zone.id}/settings`, "PATCH", form);
      notify(tr("Settings saved. The device confirms them when it is online."));
      onDone();
      onClose();
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title="Coop settings" maxWidth="max-w-3xl">
      <form onSubmit={submit} className="space-y-6 text-sm">
        <p>
          {tr("Zone")}: <b>{pick(zone)}</b>
        </p>
        <fieldset>
          <legend className="mb-3 text-base font-semibold">{tr("Exhaust fan")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {numberField("fan_on", msg("Switch on above (°C)"), 26, 38)}
            {numberField("fan_off", msg("Switch off below (°C)"), 24, 37.5)}
          </div>
          <Check label="Run the fan when the air sensor fails" checked={form.fan_on_fault} onChange={(fan_on_fault) => setForm({ ...form, fan_on_fault })} />
        </fieldset>
        <fieldset>
          <legend className="mb-3 text-base font-semibold">{tr("Lights")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Switch on at">
              <Input className="h-11" type="time" required value={form.lights_on} onChange={(e) => setForm({ ...form, lights_on: e.target.value })} />
            </Field>
            {numberField("light_hours", msg("Hours of light"), 0, 24)}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-3 text-base font-semibold">{tr("Heat lamp")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">{numberField("lamp_setpoint", msg("Brooder target (°C)"), 20, 35)}</div>
          <Check label="Change the target with the age of the flock" checked={form.brooding_enabled} onChange={(brooding_enabled) => setForm({ ...form, brooding_enabled })} />
          {form.brooding_enabled && (
            <div className="space-y-3 rounded-lg border border-border bg-muted/40 p-4">
              <Field label="First day of the flock">
                <Input className="h-11" type="date" required value={form.brooding_start ?? ""} onChange={(e) => setForm({ ...form, brooding_start: e.target.value || null })} />
              </Field>
              {form.brooding_steps.map((s, i) => (
                <div key={i} className="grid grid-cols-[1fr_1fr_auto] items-end gap-3">
                  <Field label="From day">
                    <Input className="h-11" type="number" inputMode="numeric" required min={1} max={100} value={s.day || ""} onChange={(e) => step(i, { day: Number(e.target.value) })} />
                  </Field>
                  <Field label="Target (°C)">
                    <Input className="h-11" type="number" inputMode="decimal" required min={20} max={35} step={0.5} value={s.setpoint || ""} onChange={(e) => step(i, { setpoint: Number(e.target.value) })} />
                  </Field>
                  <Button type="button" variant="outline" size="lg" aria-label={tr("Remove step {n}", { n: i + 1 })} onClick={() => setForm({ ...form, brooding_steps: form.brooding_steps.filter((_, n) => n !== i) })}>
                    <Trash2 className="size-4" />
                  </Button>
                </div>
              ))}
              {form.brooding_steps.length < 12 && (
                <Button
                  type="button"
                  variant="outline"
                  size="lg"
                  onClick={() => {
                    const last = form.brooding_steps[form.brooding_steps.length - 1];
                    setForm({ ...form, brooding_steps: [...form.brooding_steps, last ? { day: last.day + 7, setpoint: Math.max(20, last.setpoint - 3) } : { day: 1, setpoint: form.lamp_setpoint }] });
                  }}
                >
                  <Plus className="size-4" />
                  {tr("Add a step")}
                </Button>
              )}
            </div>
          )}
        </fieldset>
        <fieldset>
          <legend className="mb-3 text-base font-semibold">{tr("Temperature probes")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {probeField("brooder_probe", msg("Brooder probe"))}
            {probeField("water_probe", msg("Drinking water probe"))}
          </div>
        </fieldset>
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
