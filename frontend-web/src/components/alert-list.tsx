"use client";

import { AlertTriangle, Check, CircleCheckBig, Info, OctagonAlert } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { AlertPhotos } from "@/components/cameras";
import { Empty, SeverityBadge, useAction } from "@/components/common";
import { Bubble } from "@/components/kit";
import { useLive } from "@/components/live";
import { Button } from "@/components/ui";
import { api } from "@/lib/api";
import type { Alert } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export function AlertList({ alerts, empty, onChange }: { alerts: Alert[]; empty: string; onChange: () => void }) {
  if (!alerts.length) return <Empty text={empty} icon={CircleCheckBig} />;
  return (
    <ul className="divide-y divide-border/70">
      {alerts.map((a) => (
        <Row key={a.id} alert={a} onChange={onChange} />
      ))}
    </ul>
  );
}

const LOOK = {
  critical: [OctagonAlert, "bg-danger-soft text-danger"],
  warning: [AlertTriangle, "bg-warning-soft text-warning"],
  info: [Info, "bg-info-soft text-info"],
} as const;

function Row({ alert: a, onChange }: { alert: Alert; onChange: () => void }) {
  const { tr, pick, can, lang } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const d = a.details;
  const place = [pick(d.names, "zone"), pick(d.names, "device")].filter(Boolean).join(" · ");
  const devices = (lang === "km" ? d.devices_km : d.devices_en) ?? [];
  const [icon, tone] = LOOK[a.severity];
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-5">
      <div className="flex min-w-0 flex-1 basis-64 items-start gap-3.5">
      <Bubble icon={icon} tone={a.cleared_at ? "bg-foreground/[0.07] text-muted-foreground" : tone} />
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold">{pick(d, "title")}</span>
          <SeverityBadge severity={a.severity} />
        </div>
        {place && <p className="text-sm">{place}</p>}
        {d.value !== null && d.value !== undefined && (
          <p className="text-sm tabular-nums">
            {tr("Value {value} {unit}, limit {limit} {unit}", { value: d.value, limit: d.threshold ?? "–", unit: d.unit ?? "" })}
          </p>
        )}
        {devices.length > 0 && <p className="text-sm">{devices.join(", ")}</p>}
        {pick(d, "hint") && <p className="text-sm text-muted-foreground">{pick(d, "hint")}</p>}
        <p className="text-xs text-muted-foreground">
          {format.dateTime(a.raised_at)}
          {a.cleared_at && ` → ${format.dateTime(a.cleared_at)}`}
          {a.acked_at && ` · ${tr("Acknowledged by {name} at {time}", { name: a.acked_by ?? "–", time: format.time(a.acked_at) })}`}
        </p>
        <AlertPhotos photos={a.photos} />
      </div>
      </div>
      {!a.cleared_at && !a.acked_at && can("alerts.ack") && (
        <Button
          variant="soft"
          size="lg"
          disabled={busy || !connected}
          onClick={async () => {
            if (await run(() => api(`/alerts/${a.id}/ack`, "POST"))) onChange();
          }}
        >
          <Check className="size-4" />
          {tr("Acknowledge")}
        </Button>
      )}
    </li>
  );
}
