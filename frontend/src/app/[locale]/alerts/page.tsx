"use client";

import { Bell, Check } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart } from "@/components/charts";
import { Empty, Load, Segmented, SeverityBadge } from "@/components/common";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, PageHeader, PaginationBar, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { SEVERITIES } from "@/lib/labels";
import type { Alert, Paged, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

const PAGE_SIZE = 25;

export default function AlertsPage() {
  const { tr, pick, can, errorText } = useAuth();
  const { connected, notify } = useLive();
  const format = useFormat();
  const [scope, setScope] = useState<"active" | "all">("active");
  const [severity, setSeverity] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [page, setPage] = useState(1);
  const [busyId, setBusyId] = useState<string | null>(null);

  const canAck = can("alerts.ack");
  const zones = useApi<Zone[]>("/zones");
  const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
  if (scope === "active") params.set("active", "true");
  if (severity) params.set("severity", severity);
  if (zoneId) params.set("zone_id", zoneId);

  const alerts = useApi<Paged<Alert>>(`/alerts?${params.toString()}`, ["alert."]);

  const acknowledge = async (id: string) => {
    setBusyId(id);
    try {
      await api(`/alerts/${id}/ack`, "POST");
      notify(tr("Alert acknowledged."));
      void alerts.reload();
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <PageHeader
        title={tr("Alerts")}
        subtitle={tr(canAck ? "Active and past alerts." : "Read-only log of active and past alerts.")}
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
          <div className="space-y-4">
            <BarMetricChart
              title="Alerts by severity"
              data={[
                { label: tr("Critical"), value: data.items.filter((a) => a.severity === "critical").length, color: "#e11d48" },
                { label: tr("Warning"), value: data.items.filter((a) => a.severity === "warning").length, color: "#f59e0b" },
                { label: tr("Info"), value: data.items.filter((a) => a.severity === "info").length, color: "#3b82f6" },
              ]}
            />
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
                      <div className="flex items-center gap-2">
                        {canAck && !a.cleared_at && !a.acked_at && (
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={!connected || busyId === a.id}
                            onClick={() => void acknowledge(a.id)}
                          >
                            <Check className="size-3.5" />
                            {tr("Acknowledge")}
                          </Button>
                        )}
                        <span className="text-xs text-muted-foreground tabular-nums">{format.dateTime(a.raised_at)}</span>
                      </div>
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
                          {tr("Acknowledged")}: {format.dateTime(a.acked_at)}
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
          </div>
        )}
      </Load>
    </>
  );
}
