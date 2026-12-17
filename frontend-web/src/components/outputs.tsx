"use client";

import { CookingPot, Fan, Heater, Lamp, Lightbulb, Loader2, Power, RotateCcw, TriangleAlert } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Confirm, Field, OnlineBadge, useAction, useCountdown } from "@/components/common";
import { useLive } from "@/components/live";
import { Badge, Button, Input } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { FAILSAFES, SOURCES } from "@/lib/labels";
import type { Output } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const ICONS = { lamp: Lamp, fan: Fan, appliance: CookingPot, heat_lamp: Heater, lights: Lightbulb } as const;

/** One lamp, fan or appliance: the state that the node reported, and its control (FR-HOUSE-01, -02, -11). */
export function OutputRow({ output: o, poultry = false, onChange }: { output: Output; poultry?: boolean; onChange: () => void }) {
  const { tr, pick, can } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const [dialog, setDialog] = useState<"on" | "off" | null>(null);
  const left = useCountdown(o.on || poultry ? o.remaining_sec : null, o.state_ts ?? undefined);
  const Icon = ICONS[o.type as keyof typeof ICONS] ?? Power;
  const usable = o.online && o.is_enabled && connected && !busy;
  const forced = !!o.source && o.source in FAILSAFES;
  const overridden = o.source === "override";

  const send = async (action: "on" | "off" | "auto", body: object = {}) => {
    const done = { on: tr("{name} is on.", { name: pick(o) }), off: tr("{name} is off.", { name: pick(o) }), auto: tr("{name} is automatic again.", { name: pick(o) }) }[action];
    await run(() => api(`/devices/${o.id}/commands`, "POST", { action, ...body }), done);
    onChange(); // also after an error, so the screen shows the state of the device again (FR-HOUSE-03)
  };
  const ask = (action: "on" | "off") => {
    if (poultry || (action === "on" && o.safety_class === "high_power")) setDialog(action);
    else void send(action);
  };

  const why = forced ? FAILSAFES[o.source as string] : SOURCES[o.source ?? ""];
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3 sm:px-5">
      <div className="flex min-w-0 flex-1 basis-56 items-start gap-3">
        <span className={`mt-0.5 grid size-10 shrink-0 place-items-center rounded-xl ${o.on && o.online ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"}`}>
          <Icon className="size-5" />
        </span>
        <div className="min-w-0 space-y-1">
          <p className="break-words text-sm font-semibold">{pick(o)}</p>
          <div className="flex flex-wrap items-center gap-1.5">
            {o.on === null || !o.is_enabled ? (
              <Badge>{o.is_enabled ? tr("Unknown") : tr("Disabled")}</Badge>
            ) : (
              <Badge tone={!o.online ? "slate" : o.on ? "emerald" : "slate"}>{o.on ? tr("On") : tr("Off")}</Badge>
            )}
            {!o.online && <OnlineBadge online={false} />}
            {o.maintenance && o.online && <Badge tone="amber">{tr("Maintenance mode")}</Badge>}
            {forced && o.online && (
              <Badge tone="amber" className="whitespace-normal">
                <TriangleAlert className="size-3" />
                {tr("Safety rule")}
              </Badge>
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            {o.cutoff ? tr("Stopped at its time limit") : why ? tr(why) : ""}
            {left > 0 && ` · ${tr("{time} left", { time: format.duration(left) })}`}
            {(o.cutoff || why) && " · "}
            {tr("Updated {time}", { time: format.seconds(o.state_ts) })}
          </p>
        </div>
      </div>
      {can("control") && (
        <div className="flex flex-wrap gap-2">
          {busy && <Loader2 className="size-5 animate-spin self-center text-primary" aria-label={tr("Waiting for the device")} />}
          {poultry && overridden && (
            <Button size="lg" variant="outline" disabled={!usable} onClick={() => void send("auto")}>
              <RotateCcw className="size-4" />
              {tr("Auto")}
            </Button>
          )}
          <Button size="lg" className="min-w-28" variant={o.on ? "outline" : "primary"} disabled={!usable} onClick={() => ask(o.on ? "off" : "on")}>
            <Power className="size-4" />
            {o.on ? tr("Turn off") : tr("Turn on")}
          </Button>
        </div>
      )}
      {dialog && poultry && (
        <OverrideDialog
          output={o}
          action={dialog}
          onClose={() => setDialog(null)}
          onConfirm={(minutes) => {
            setDialog(null);
            void send(dialog, { duration_sec: minutes * 60 });
          }}
        />
      )}
      {dialog && !poultry && (
        <StrongDialog
          output={o}
          onClose={() => setDialog(null)}
          onConfirm={(minutes) => {
            setDialog(null);
            void run(async () => {
              const { token } = await api<{ token: string }>(`/devices/${o.id}/confirm`, "POST");
              await api(`/devices/${o.id}/commands`, "POST", { action: "on", token, ...(minutes && { duration_sec: minutes * 60 }) });
            }, tr("{name} is on.", { name: pick(o) })).then(onChange);
          }}
        />
      )}
    </li>
  );
}

/** FR-HOUSE-08: the question names the appliance and its longest runtime. */
function StrongDialog({ output: o, onClose, onConfirm }: { output: Output; onClose: () => void; onConfirm: (minutes: number | null) => void }) {
  const { tr, pick } = useAuth();
  const max = Math.floor((o.max_runtime_sec ?? 3600) / 60);
  const [minutes, setMinutes] = useState(String(max));
  const n = Number(minutes);
  return (
    <Confirm open title="Turn on a strong appliance" action="Turn on" danger disabled={!Number.isInteger(n) || n < 1 || n > max} onClose={onClose} onConfirm={() => onConfirm(n === max ? null : n)}>
      <p className="text-base font-semibold">{pick(o)}</p>
      <p>{tr("It can run for at most {minutes} minutes. Then the device switches it off by itself.", { minutes: max })}</p>
      <Field label="Switch off after (minutes)" hint={tr("{min} to {max}", { min: 1, max })}>
        <Input className="h-11" type="number" inputMode="numeric" min={1} max={max} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
      </Field>
      <p className="flex gap-2 rounded-lg border border-warning/30 bg-warning-soft p-3 text-warning">
        <TriangleAlert className="size-5 shrink-0" />
        {tr("Make sure that the appliance is ready and that nothing near it can burn.")}
      </p>
    </Confirm>
  );
}

/** FR-POULTRY-15: a manual command always has an end. */
function OverrideDialog({ output: o, action, onClose, onConfirm }: { output: Output; action: "on" | "off"; onClose: () => void; onConfirm: (minutes: number) => void }) {
  const { tr, pick } = useAuth();
  const [minutes, setMinutes] = useState("60");
  const n = Number(minutes);
  return (
    <Confirm
      open
      title={action === "on" ? msg("Turn on by hand") : msg("Turn off by hand")}
      action={action === "on" ? msg("Turn on") : msg("Turn off")}
      disabled={!Number.isInteger(n) || n < 1 || n > 720}
      onClose={onClose}
      onConfirm={() => onConfirm(n)}
    >
      <p className="text-base font-semibold">{pick(o)}</p>
      <Field label="Back to automatic after (minutes)" hint="1 to 720 minutes. Auto returns at once.">
        <Input className="h-11" type="number" inputMode="numeric" min={1} max={720} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
      </Field>
      <p className="text-muted-foreground">{tr("The safety rules for heat stay active.")}</p>
    </Confirm>
  );
}
