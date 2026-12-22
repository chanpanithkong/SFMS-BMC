"use client";

import { CookingPot, Fan, Heater, Lamp, Lightbulb, Loader2, Power, TriangleAlert, Zap } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Confirm, Minutes, OnlineBadge, useAction, useCountdown } from "@/components/common";
import { Bubble, Switch } from "@/components/kit";
import { useLive } from "@/components/live";
import { Badge, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { FAILSAFES, SOURCES } from "@/lib/labels";
import type { Output } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const ICONS = { lamp: Lamp, fan: Fan, appliance: CookingPot, heat_lamp: Heater, lights: Lightbulb } as const;

/** What one lamp, fan or appliance reported, in words, and how to switch it (FR-HOUSE-01, -02, -11). */
function useOutput(o: Output, poultry: boolean, onChange: () => void) {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const [dialog, setDialog] = useState<"on" | "off" | null>(null);
  const left = useCountdown(o.on || poultry ? o.remaining_sec : null, o.state_ts ?? undefined);
  const forced = !!o.source && o.source in FAILSAFES;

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

  return {
    busy,
    send,
    ask,
    glows: !!o.on && o.online,
    usable: o.online && o.is_enabled && connected && !busy,
    state: !o.is_enabled ? tr("Disabled") : o.on === null ? tr("Unknown") : o.on ? tr("On") : tr("Off"),
    left: left > 0 ? tr("{time} left", { time: format.duration(left) }) : "",
    why: o.cutoff ? tr("Stopped at its time limit") : why ? tr(why) : "",
    updated: tr("Updated {time}", { time: format.seconds(o.state_ts) }),
    badges: (
      <>
        {!o.online && <OnlineBadge online={false} />}
        {o.maintenance && o.online && <Badge tone="amber" className="whitespace-normal">{tr("Maintenance mode")}</Badge>}
        {forced && o.online && (
          <Badge tone="amber" className="whitespace-normal">
            <TriangleAlert className="size-3" />
            {tr("Safety rule")}
          </Badge>
        )}
      </>
    ),
    dialogs: (
      <>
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
      </>
    ),
  };
}

const iconOf = (o: Output) => ICONS[o.type as keyof typeof ICONS] ?? Power;

/** A lamp, fan or appliance of a house as a large tile. It glows while the device reports that it is on. */
export function OutputTile({ output: o, onChange }: { output: Output; onChange: () => void }) {
  const { pick, can, tr } = useAuth();
  const x = useOutput(o, false, onChange);
  return (
    <li className={cn("flex min-w-0 flex-col gap-3 rounded-xl border p-3.5 transition-colors sm:p-4", x.glows ? "border-house/50 bg-gradient-to-br from-house/20 to-house/[0.06]" : "border-border/60 bg-foreground/[0.025]")}>
      <div className="flex items-start justify-between gap-2">
        <Bubble icon={iconOf(o)} tone={x.glows ? "bg-house text-card" : "bg-foreground/[0.07] text-muted-foreground"} />
        {can("control") && <Switch on={!!o.on} label={pick(o)} busy={x.busy} disabled={!x.usable} tone="bg-house" onChange={() => x.ask(o.on ? "off" : "on")} />}
      </div>
      <div className="min-w-0">
        <p className="break-words text-sm font-bold">{pick(o)}</p>
        <p className={cn("text-sm font-semibold", x.glows ? "text-house" : "text-muted-foreground")}>
          {x.state}
          {x.left && ` · ${x.left}`}
        </p>
        <div className="mt-1.5 flex flex-wrap gap-1.5 empty:hidden">
          {x.badges}
          {o.safety_class === "high_power" && (
            <Badge className="whitespace-normal">
              <Zap className="size-3" />
              {tr("Strong appliance")}
            </Badge>
          )}
        </div>
      </div>
      <p className="mt-auto text-xs text-muted-foreground">
        {x.why && <span className="block">{x.why}</span>}
        {x.updated}
      </p>
      {x.dialogs}
    </li>
  );
}

/** Fan, heat lamp or lights of a coop: automatic, or by hand for a set time (FR-POULTRY-15). */
export function OutputRow({ output: o, onChange }: { output: Output; onChange: () => void }) {
  const { tr, pick, can } = useAuth();
  const x = useOutput(o, true, onChange);
  const mode = o.source !== "override" ? "auto" : o.on ? "on" : "off";
  return (
    <li className="px-4 py-4 sm:px-5">
      <div className="flex items-start gap-3.5">
        <Bubble icon={iconOf(o)} tone={x.glows ? "bg-poultry text-card" : "bg-foreground/[0.07] text-muted-foreground"} />
        <div className="min-w-0 flex-1">
          <p className="break-words text-sm font-bold">{pick(o)}</p>
          <p className="text-xs text-muted-foreground">
            {[x.why, x.left, x.updated].filter(Boolean).join(" · ")}
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-1.5">
          {x.busy && <Loader2 className="size-5 animate-spin text-primary" aria-label={tr("Waiting for the device")} />}
          <Badge tone={x.glows ? "emerald" : "slate"} dot={x.glows}>
            {x.state}
          </Badge>
          {x.badges}
        </div>
      </div>
      {can("control") && (
        <div role="group" aria-label={pick(o)} className="mt-3 grid grid-cols-3 rounded-xl bg-foreground/[0.06] p-1">
          {(["auto", "on", "off"] as const).map((m) => (
            <button
              key={m}
              type="button"
              aria-pressed={mode === m}
              disabled={!x.usable}
              onClick={() => (m === "auto" ? mode !== "auto" && void x.send("auto") : x.ask(m))}
              className={cn(
                "min-h-11 cursor-pointer rounded-lg text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-50",
                mode === m ? "bg-primary font-bold text-primary-foreground shadow-sm" : "font-medium text-muted-foreground hover:bg-card hover:text-foreground"
              )}
            >
              {m === "auto" ? tr("Auto") : m === "on" ? tr("On") : tr("Off")}
            </button>
          ))}
        </div>
      )}
      {x.dialogs}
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
      <Minutes label="Switch off after (minutes)" hint={tr("{min} to {max}", { min: 1, max })} max={max} value={minutes} onChange={setMinutes} />
      <p className="flex gap-2 rounded-lg border border-warning/20 bg-warning-soft p-3 text-warning">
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
      <Minutes label="Back to automatic after (minutes)" hint="1 to 720 minutes. Auto returns at once." max={720} value={minutes} onChange={setMinutes} />
      <p className="text-muted-foreground">{tr("The safety rules for heat stay active.")}</p>
    </Confirm>
  );
}
