"use client";

import { CalendarClock, ChevronDown, Pencil, Plus, Trash2, TriangleAlert } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Confirm, DayChips, Empty, Field, FormButtons, Load, useAction } from "@/components/common";
import { Bubble, PLACES, Switch } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, cn, Input, Modal, PageHeader, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api, ApiError } from "@/lib/api";
import { ACTIONS, DAYS, REASONS, SCHEDULE_RESULTS } from "@/lib/labels";
import type { Output, Schedule, SwitchAction, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

type Target = Output & { zone: Zone };
const TONES: Record<string, "emerald" | "amber" | "rose" | "slate"> = { success: "emerald", skipped: "slate", missed: "amber" };

export default function SchedulesPage() {
  const { tr, pick, can } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const schedules = useApi<Schedule[]>("/schedules", ["schedule."], 60000);
  const zones = useApi<Zone[]>("/zones");
  const [editing, setEditing] = useState<Schedule | "new" | null>(null);
  const [removing, setRemoving] = useState<Schedule | null>(null);

  const targets: Target[] = (zones.data ?? []).flatMap((zone) => ((zone.outputs ?? zone.poultry?.outputs ?? zone.irrigation?.beds ?? []) as Output[]).filter((o) => o.is_enabled).map((o) => ({ ...o, zone })));
  const may = (s: { safety_class: string }) => can("schedules") && (s.safety_class !== "high_power" || can("schedules.high_power"));
  const reload = () => void schedules.reload();

  const enable = async (s: Schedule) => {
    await run(async () => {
      try {
        await api(`/schedules/${s.id}`, "PATCH", { is_enabled: !s.is_enabled });
      } catch (e) {
        // A conflict or a strong appliance needs a decision, which the form asks for
        if (!(e instanceof ApiError) || !["schedule_conflict", "unattended_warning"].includes(e.code)) throw e;
        setEditing({ ...s, is_enabled: true });
      }
    });
    reload();
  };

  return (
    <>
      <PageHeader
        title="Schedules"
        subtitle="Switch lamps, fans and appliances at set times. Times are in Phnom Penh time."
        icon={CalendarClock}
        action={
          can("schedules") && (
            <Button size="lg" onClick={() => setEditing("new")} disabled={!connected || !targets.some(may)}>
              <Plus className="size-4" />
              {tr("New schedule")}
            </Button>
          )
        }
      />
      <Load of={schedules}>
        {(all) =>
          all.length ? (
            <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
              {all.map((s) => (
                <Card key={s.id} className="flex h-full flex-col p-4 sm:p-5">
                  <div className="flex items-center justify-between gap-3">
                    <p className={cn("text-4xl font-bold tracking-tight tabular-nums", !s.is_enabled && "text-muted-foreground")}>{s.time_local}</p>
                    {may(s) ? (
                      <Switch
                        on={s.is_enabled}
                        label={tr("Schedule at {time}: {name}", { time: s.time_local, name: pick(s.device) })}
                        disabled={!connected || busy}
                        onChange={() => void enable(s)}
                      />
                    ) : (
                      !s.is_enabled && <Badge>{tr("Switched off")}</Badge>
                    )}
                  </div>
                  <div className="mt-3">
                    <DayChips days={s.days_of_week} />
                  </div>
                  <div className="mt-4 flex items-center gap-3.5">
                    <Bubble icon={PLACES[s.zone.type].icon} tone={PLACES[s.zone.type].tone} />
                    <div className="min-w-0 flex-1">
                      <h2 className="break-words text-sm font-bold">
                        {pick(s.device)}: {tr(ACTIONS[s.action])}
                        {s.duration_sec && ` · ${format.duration(s.duration_sec)}`}
                      </h2>
                      <p className="text-sm text-muted-foreground">{pick(s.zone)}</p>
                    </div>
                    {s.safety_class === "high_power" && (
                      <Badge tone="amber">
                        <TriangleAlert className="size-3" />
                        {tr("Strong appliance")}
                      </Badge>
                    )}
                  </div>
                  <div className="mt-4 grid gap-2 text-sm">
                    <p className="flex flex-wrap items-center gap-2">
                      <span className="text-muted-foreground">{tr("Last run")}</span>
                      {s.last ? (
                        <>
                          <Badge tone={TONES[s.last.result] ?? "rose"}>{tr(SCHEDULE_RESULTS[s.last.result] ?? s.last.result)}</Badge>
                          <span className="tabular-nums">{format.dateTime(s.last.due)}</span>
                          {s.last.reason && s.last.reason !== s.last.result && <span>{tr(REASONS[s.last.reason] ?? s.last.reason)}</span>}
                        </>
                      ) : (
                        tr("Not yet")
                      )}
                    </p>
                    {s.next.length > 0 && (
                      <details className="group">
                        <summary className="flex min-h-11 cursor-pointer list-none flex-wrap items-center gap-x-2 rounded-lg [&::-webkit-details-marker]:hidden">
                          <span className="text-muted-foreground">{tr("Next 5 times")}</span>
                          <span className="font-semibold tabular-nums group-open:hidden">{format.dateTime(s.next[0])}</span>
                          <ChevronDown aria-hidden className="size-4 text-muted-foreground transition-transform group-open:rotate-180" />
                        </summary>
                        <ol className="grid gap-1 rounded-lg bg-foreground/[0.035] px-4 py-3 tabular-nums">
                          {s.next.map((t) => (
                            <li key={t}>{format.dateTime(t)}</li>
                          ))}
                        </ol>
                      </details>
                    )}
                  </div>
                  {may(s) && (
                    <div className="mt-auto flex flex-wrap gap-2 pt-4">
                      <Button variant="outline" size="lg" className="flex-1" disabled={!connected} onClick={() => setEditing(s)}>
                        <Pencil className="size-4" />
                        {tr("Edit")}
                      </Button>
                      <Button variant="outline" size="lg" className="flex-1 text-danger" disabled={!connected} onClick={() => setRemoving(s)}>
                        <Trash2 className="size-4" />
                        {tr("Delete")}
                      </Button>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          ) : (
            <Empty text="No schedules yet. The light and climate programme of a coop runs by itself and needs none." icon={CalendarClock} />
          )
        }
      </Load>
      {editing && <Editor schedule={editing === "new" ? null : editing} targets={targets.filter(may)} onClose={() => setEditing(null)} onDone={reload} />}
      <Confirm
        open={removing !== null}
        title="Delete schedule"
        action="Delete"
        danger
        busy={busy}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          if (await run(() => api(`/schedules/${removing?.id}`, "DELETE"), tr("Schedule deleted."))) reload();
          setRemoving(null);
        }}
      >
        <p>{tr("{name} will no longer be switched at {time}.", { name: pick(removing?.device), time: removing?.time_local ?? "" })}</p>
      </Confirm>
    </>
  );
}

function Editor({ schedule, targets, onClose, onDone }: { schedule: Schedule | null; targets: Target[]; onClose: () => void; onDone: () => void }) {
  const { tr, pick, errorText } = useAuth();
  const { connected, notify } = useLive();
  const [form, setForm] = useState({
    device_id: schedule?.device_id ?? targets[0]?.id ?? "",
    action: (schedule?.action ?? "on") as SwitchAction,
    days_of_week: schedule?.days_of_week ?? [1, 2, 3, 4, 5, 6, 7],
    time_local: schedule?.time_local ?? "06:00",
    is_enabled: schedule?.is_enabled ?? true,
  });
  const [minutes, setMinutes] = useState(schedule?.duration_sec ? String(schedule.duration_sec / 60) : "");
  const [accepted, setAccepted] = useState(false);
  const [conflict, setConflict] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const target = targets.find((t) => t.id === form.device_id);
  const poultry = target?.zone.type === "poultry";
  const bed = target?.zone.type === "irrigation"; // a bed always waters for a set time (FR-IRR-41)
  const strong = target?.safety_class === "high_power" && form.action === "on";
  const timed = form.action !== "auto" && (poultry || form.action === "on");
  const needsTime = target?.safety_class === "high_power" || bed;
  const max = poultry ? 720 : bed ? 60 : target?.safety_class === "high_power" ? Math.floor((target.max_runtime_sec ?? 3600) / 60) : 1440;
  const set = (patch: Partial<typeof form>) => {
    setForm({ ...form, ...patch });
    setConflict(null); // the answer was about the earlier values
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!form.days_of_week.length) return setError(tr("Choose at least one day."));
    setBusy(true);
    const body = { ...form, duration_sec: timed && minutes ? Math.round(Number(minutes) * 60) : null, accept_conflict: conflict !== null, accept_unattended: strong && accepted };
    try {
      await api(schedule ? `/schedules/${schedule.id}` : "/schedules", schedule ? "PATCH" : "POST", body);
      notify(tr("Schedule saved."));
      onDone();
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.code === "schedule_conflict" && err.details) setConflict(err.details);
      else setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={schedule ? msg("Edit schedule") : msg("New schedule")} maxWidth="max-w-xl">
      <form onSubmit={submit} className="space-y-5 text-sm">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Device" className="sm:col-span-2">
            <Select
              value={form.device_id}
              onChange={(e) => {
                const house = targets.find((t) => t.id === e.target.value)?.zone.type === "house";
                setAccepted(false);
                set({ device_id: e.target.value, ...(house && form.action === "auto" && { action: "on" as const }) });
              }}
            >
              {targets.map((t) => (
                <option key={t.id} value={t.id}>
                  {`${pick(t.zone)} · ${pick(t)}`}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Action">
            <Select value={form.action} onChange={(e) => set({ action: e.target.value as SwitchAction })}>
              {(Object.keys(ACTIONS) as SwitchAction[])
                .filter((a) => a !== "auto" || poultry)
                .map((a) => (
                  <option key={a} value={a}>
                    {tr(ACTIONS[a])}
                  </option>
                ))}
            </Select>
          </Field>
          <Field label="Time">
            <Input className="h-11" type="time" required value={form.time_local} onChange={(e) => set({ time_local: e.target.value })} />
          </Field>
          {timed && (
            <div className="grid gap-1.5 sm:col-span-2">
              <Field label={poultry ? msg("Back to automatic after (minutes)") : bed ? msg("Water for (minutes)") : msg("Switch off after (minutes)")}>
                <Input className="h-11" type="number" inputMode="numeric" required={needsTime} min={1} max={max} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
              </Field>
              <p className="text-xs text-muted-foreground">
                {needsTime
                  ? tr("{min} to {max}", { min: 1, max })
                  : poultry
                    ? tr("{min} to {max}. Empty means 60 minutes.", { min: 1, max })
                    : tr("{min} to {max}. Empty means that it stays on.", { min: 1, max })}
              </p>
            </div>
          )}
        </div>
        <fieldset>
          <legend className="mb-1.5 font-medium">{tr("Days")}</legend>
          <div className="flex flex-wrap gap-2">
            {DAYS.map((name, i) => {
              const on = form.days_of_week.includes(i + 1);
              return (
                <button
                  key={name}
                  type="button"
                  aria-pressed={on}
                  onClick={() => set({ days_of_week: on ? form.days_of_week.filter((d) => d !== i + 1) : [...form.days_of_week, i + 1].sort() })}
                  className={cn("min-h-11 min-w-11 cursor-pointer rounded-lg border px-3 font-medium", on ? "border-primary bg-primary text-primary-foreground" : "border-input bg-background text-muted-foreground")}
                >
                  {tr(name)}
                </button>
              );
            })}
          </div>
        </fieldset>
        <Check label="Schedule is switched on" checked={form.is_enabled} onChange={(is_enabled) => set({ is_enabled })} />
        {strong && (
          <div className="rounded-lg border border-warning/20 bg-warning-soft p-3 text-warning">
            <p className="flex gap-2 font-medium">
              <TriangleAlert className="size-5 shrink-0" />
              {tr("This strong appliance will start while nobody may be there. It can cause a fire if something is wrong.")}
            </p>
            <Check label="I accept this risk" checked={accepted} onChange={setAccepted} />
          </div>
        )}
        {conflict && (
          <p role="alert" className="flex gap-2 rounded-lg border border-warning/20 bg-warning-soft p-3 font-medium text-warning">
            <TriangleAlert className="size-5 shrink-0" />
            {tr("Another schedule does something else at almost the same time: {name}, {action} at {time}. You can change this one or save it anyway.", {
              name: pick(conflict),
              action: tr(ACTIONS[conflict.action as SwitchAction]),
              time: conflict.time_local,
            })}
          </p>
        )}
        {error && (
          <p role="alert" className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-danger">
            {error}
          </p>
        )}
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !connected || !target || (strong && !accepted)}>
            {conflict ? tr("Save anyway") : tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
