"use client";

import { Check } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { AlertPhotos } from "@/components/cameras";
import { Empty, SeverityBadge, useAction } from "@/components/common";
import { useLive } from "@/components/live";
import { Button } from "@/components/ui";
import { api } from "@/lib/api";
import type { Alert } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export function AlertList({ alerts, empty, onChange }: { alerts: Alert[]; empty: string; onChange: () => void }) {
  if (!alerts.length) return <Empty text={empty} />;
  return (
    <ul className="divide-y divide-border">
      {alerts.map((a) => (
        <Row key={a.id} alert={a} onChange={onChange} />
      ))}
    </ul>
  );
}

function Row({ alert: a, onChange }: { alert: Alert; onChange: () => void }) {
  const { tr, pick, can, lang } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const d = a.details;
  const place = [pick(d.names, "zone"), pick(d.names, "device")].filter(Boolean).join(" · ");
  const devices = (lang === "km" ? d.devices_km : d.devices_en) ?? [];
  return (
    <li className="flex flex-wrap items-start justify-between gap-3 px-4 py-3 sm:px-5">
      <div className="min-w-0 flex-1 basis-60 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={a.severity} />
          <span className="text-sm font-semibold">{pick(d, "title")}</span>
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
      {!a.cleared_at && !a.acked_at && can("alerts.ack") && (
        <Button
          variant="outline"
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
