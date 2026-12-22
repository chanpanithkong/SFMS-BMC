"use client";

import { Activity, Boxes, DatabaseBackup, Server } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { HealthBadge, Load } from "@/components/common";
import { useApi } from "@/components/live";
import { PageHeader, Section } from "@/components/ui";
import { HEALTH } from "@/lib/labels";
import type { Health } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export default function SystemPage() {
  const { tr } = useAuth();
  const format = useFormat();
  const health = useApi<Health>("/admin/system/health", undefined, 10000);
  return (
    <>
      <PageHeader title="System health" subtitle="The server and its services. Updated every 10 seconds." icon={Activity} />
      <Load of={health}>
        {(h) => (
          <div className="grid items-start gap-5 lg:grid-cols-3">
            <Section title="Server" icon={Server}>
              <ul className="space-y-4 text-sm">
                {Object.entries(h.host).map(([k, item]) => (
                  <li key={k}>
                    <div className="flex items-center justify-between gap-2">
                      <span>{tr(HEALTH[k])}</span>
                      <span className="flex items-center gap-2 tabular-nums">
                        {item.value !== null && `${Math.round(Number(item.value))} ${k === "cpu_temp" ? "°C" : "%"}`}
                        <HealthBadge status={item.status} />
                      </span>
                    </div>
                    {item.value !== null && (
                      <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-foreground/[0.09]" aria-hidden>
                        <div className={`h-full rounded-full ${{ ok: "bg-success", warning: "bg-warning", critical: "bg-danger", unknown: "" }[item.status]}`} style={{ width: `${Math.min(100, Number(item.value))}%` }} />
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </Section>
            <Section title="Services" icon={Boxes}>
              <ul className="space-y-3 text-sm">
                {Object.entries(h.services).map(([k, item]) => (
                  <li key={k} className="flex items-center justify-between gap-2">
                    <span>{tr(HEALTH[k])}</span>
                    <HealthBadge status={item.status} />
                  </li>
                ))}
              </ul>
            </Section>
            <Section title="Last backup" icon={DatabaseBackup}>
              <div className="space-y-3 text-sm">
                <HealthBadge status={h.backup.status} />
                <p>{h.backup.finished_at ? format.dateTime(h.backup.finished_at) : tr("No backup found")}</p>
                {h.backup.size_bytes !== null && <p>{`${(h.backup.size_bytes / 1048576).toFixed(1)} MB`}</p>}
                <p className="text-muted-foreground">{tr("A backup runs every night at 02:00.")}</p>
              </div>
            </Section>
            <p className="text-xs text-muted-foreground lg:col-span-3">{tr("Checked at {time}", { time: format.seconds(h.checked_at) })}</p>
          </div>
        )}
      </Load>
    </>
  );
}
