"use client";

import { Bell } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load, Segmented, SeverityBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader, PaginationBar, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { SEVERITIES } from "@/lib/labels";
import type { Alert, Paged, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const PAGE_SIZE = 25;

export default function AlertsPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const [scope, setScope] = useState<"active" | "all">("active");
  const [severity, setSeverity] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [page, setPage] = useState(1);

  const zones = useApi<Zone[]>("/zones");
  const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
  if (scope === "active") params.set("active", "true");
  if (severity) params.set("severity", severity);
  if (zoneId) params.set("zone_id", zoneId);

  const alerts = useApi<Paged<Alert>>(`/alerts?${params.toString()}`, ["alert."]);

  return (
    <>
      <PageHeader
        title={tr("Alerts")}
        subtitle={tr("Read-only log of active and past alerts.")}
        icon={Bell}
      />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented
          label="Show"
          value={scope}
          onChange={(v) => {
            setScope(v);
            setPage(1);
          }}
          options={[
            ["active", msg("Active")],
            ["all", msg("All")],
          ]}
        />
        <Select
          aria-label={tr("Severity")}
          value={severity}
          onChange={(e) => {
            setSeverity(e.target.value);
            setPage(1);
          }}
        >
          <option value="">{tr("All severities")}</option>
          {(["critical", "warning", "info"] as const).map((s) => (
            <option key={s} value={s}>
              {tr(SEVERITIES[s])}
            </option>
          ))}
        </Select>
        <Select
          aria-label={tr("Zone")}
          value={zoneId}
          onChange={(e) => {
            setZoneId(e.target.value);
            setPage(1);
          }}
        >
          <option value="">{tr("All zones")}</option>
          {(zones.data ?? []).map((z) => (
            <option key={z.id} value={z.id}>
              {pick(z)}
            </option>
          ))}
        </Select>
      </div>

      <Load of={alerts}>
        {(data) => (
          <Card>
            {data.items.length ? (
              <ul className="divide-y divide-border">
                {data.items.map((a) => (
                  <li key={a.id} className="space-y-1.5 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <SeverityBadge severity={a.severity} />
                        <span className="font-medium">{pick(a.details, "title")}</span>
                        {a.cleared_at ? (
                          <Badge tone="emerald">{tr("Cleared")}</Badge>
                        ) : a.acked_at ? (
                          <Badge tone="blue">{tr("Acknowledged")}</Badge>
                        ) : (
                          <Badge tone="red">{tr("Active")}</Badge>
                        )}
                      </div>
                      <span className="text-xs text-muted-foreground tabular-nums">{format.dateTime(a.raised_at)}</span>
                    </div>
                    {pick(a.details, "hint") && <p className="text-xs text-muted-foreground">{pick(a.details, "hint")}</p>}
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground tabular-nums">
                      {a.details.value !== undefined && a.details.value !== null && (
                        <span>
                          {tr("Value")}: {a.details.value} {a.details.unit ?? ""}
                        </span>
                      )}
                      {a.details.threshold !== undefined && a.details.threshold !== null && (
                        <span>
                          {tr("Threshold")}: {a.details.operator ?? ""} {a.details.threshold} {a.details.unit ?? ""}
                        </span>
                      )}
                      {a.acked_at && (
                        <span>
                          {tr("Acknowledged")}: {a.acked_by ?? "–"} ({format.dateTime(a.acked_at)})
                        </span>
                      )}
                      {a.cleared_at && (
                        <span>
                          {tr("Cleared")}: {format.dateTime(a.cleared_at)}
                        </span>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty text="No alerts match these filters." />
            )}
            <PaginationBar page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />
          </Card>
        )}
      </Load>
    </>
  );
}
