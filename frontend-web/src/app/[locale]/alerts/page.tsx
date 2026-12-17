"use client";

import { BellRing } from "lucide-react";
import { useState } from "react";
import { AlertList } from "@/components/alert-list";
import { useAuth } from "@/components/auth-provider";
import { Load, Segmented } from "@/components/common";
import { useApi } from "@/components/live";
import { Card, PageHeader, PaginationBar, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { SEVERITIES } from "@/lib/labels";
import type { Alert, Paged, Zone } from "@/lib/types";

export default function AlertsPage() {
  const { tr, pick } = useAuth();
  const [filter, setFilter] = useState<{ status: "active" | "past"; severity: string; zone_id: string }>({ status: "active", severity: "", zone_id: "" });
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(25);
  const zones = useApi<Zone[]>("/zones");
  const query = new URLSearchParams({ page: String(page), page_size: String(size), ...Object.fromEntries(Object.entries(filter).filter(([, v]) => v)) });
  const alerts = useApi<Paged<Alert>>(`/alerts?${query}`, ["alert."]);
  const set = (change: Partial<typeof filter>) => {
    setFilter({ ...filter, ...change });
    setPage(1);
  };
  return (
    <>
      <PageHeader title="Alerts" subtitle="An acknowledged alert stays active until its cause is gone, but sends no more messages." icon={BellRing} />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented label="Status" value={filter.status} onChange={(status) => set({ status })} options={[["active", msg("Active")], ["past", msg("Past")]]} />
        <div className="w-44">
          <Select aria-label={tr("Severity")} value={filter.severity} onChange={(e) => set({ severity: e.target.value })}>
            <option value="">{tr("All severities")}</option>
            {Object.entries(SEVERITIES).map(([k, v]) => (
              <option key={k} value={k}>
                {tr(v)}
              </option>
            ))}
          </Select>
        </div>
        <div className="w-52">
          <Select aria-label={tr("Zone")} value={filter.zone_id} onChange={(e) => set({ zone_id: e.target.value })}>
            <option value="">{tr("All zones")}</option>
            {(zones.data ?? []).map((z) => (
              <option key={z.id} value={z.id}>
                {pick(z)}
              </option>
            ))}
          </Select>
        </div>
      </div>
      <Card>
        <Load of={alerts}>
          {(d) => (
            <>
              <AlertList alerts={d.items} empty={filter.status === "active" ? msg("No active alerts.") : msg("No past alerts.")} onChange={alerts.reload} />
              {d.total > 10 && (
                <div className="px-4 pb-3">
                  <PaginationBar page={page} totalPages={Math.max(1, Math.ceil(d.total / size))} totalItems={d.total} pageSize={size} onPageChange={setPage} onPageSizeChange={setSize} />
                </div>
              )}
            </>
          )}
        </Load>
      </Card>
    </>
  );
}
