"use client";

import { Download, ScrollText } from "lucide-react";
import { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Field, Load, useAction } from "@/components/common";
import { useApi } from "@/components/live";
import { Button, Card, Input, PageHeader, PaginationBar, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { download } from "@/lib/api";
import { EVENT_GROUPS } from "@/lib/labels";
import type { Device, Paged } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

interface Entry {
  id: string;
  ts: string;
  event_type: string;
  severity: string | null;
  actor_type: string;
  actor: string | null;
  source_ip: string | null;
  device_en: string | null;
  device_km: string | null;
  zone_en: string | null;
  zone_km: string | null;
  result: string | null;
  details: Record<string, unknown>;
}

const ACTORS: Record<string, string> = { user: msg("User"), node: msg("Device"), system: msg("System") };

export default function AuditLogPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const { busy, run } = useAction();
  const [filter, setFilter] = useState({ from: "", to: "", user_id: "", device_id: "", event_type: "", result: "" });
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(25);
  const users = useApi<{ id: string; username: string }[]>("/admin/users");
  const devices = useApi<{ items: Device[] }>("/admin/devices");

  const query = new URLSearchParams();
  if (filter.from) query.set("from", `${filter.from}T00:00:00+07:00`);
  if (filter.to) query.set("to", new Date(new Date(`${filter.to}T00:00:00+07:00`).getTime() + 86400000).toISOString()); // the last day is included
  for (const key of ["user_id", "device_id", "event_type", "result"] as const) if (filter[key].trim()) query.set(key, filter[key].trim());
  const logs = useApi<Paged<Entry>>(`/admin/event-logs?page=${page}&page_size=${size}&${query}`);
  const set = (patch: Partial<typeof filter>) => {
    setFilter({ ...filter, ...patch });
    setPage(1);
  };

  return (
    <>
      <PageHeader
        title="Audit log"
        subtitle="Who did what, and when. Entries cannot be changed, and are kept for 365 days."
        icon={ScrollText}
        action={
          <Button variant="outline" size="lg" disabled={busy} onClick={() => void run(() => download(`/admin/event-logs/export?${query}`))}>
            <Download className="size-4" />
            {tr("Export CSV")}
          </Button>
        }
      />
      <Card className="mb-4 grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <Field label="From">
          <Input type="date" value={filter.from} onChange={(e) => set({ from: e.target.value })} />
        </Field>
        <Field label="To">
          <Input type="date" value={filter.to} onChange={(e) => set({ to: e.target.value })} />
        </Field>
        <Field label="User">
          <Select value={filter.user_id} onChange={(e) => set({ user_id: e.target.value })}>
            <option value="">{tr("All")}</option>
            {(users.data ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.username}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Device">
          <Select value={filter.device_id} onChange={(e) => set({ device_id: e.target.value })}>
            <option value="">{tr("All")}</option>
            {(devices.data?.items ?? []).map((d) => (
              <option key={d.id} value={d.id}>
                {pick(d)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Type">
          <Select value={filter.event_type} onChange={(e) => set({ event_type: e.target.value })}>
            <option value="">{tr("All")}</option>
            {Object.entries(EVENT_GROUPS).map(([k, v]) => (
              <option key={k} value={k}>
                {tr(v)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Result">
          <Input placeholder="For example ok" value={filter.result} onChange={(e) => set({ result: e.target.value })} />
        </Field>
      </Card>
      <Card>
        <Load of={logs}>
          {(d) =>
            d.items.length ? (
              <div className="px-4 pb-3 sm:px-5">
                <ul className="divide-y divide-border text-sm">
                  {d.items.map((e) => (
                    <li key={e.id}>
                      <details>
                        <summary className="grid min-h-11 cursor-pointer gap-x-4 gap-y-0.5 py-2.5 hover:bg-muted/40 sm:grid-cols-[11rem_1fr_8rem_1fr_9rem]">
                          <span className="text-muted-foreground tabular-nums">{format.seconds(e.ts)}</span>
                          <span className="min-w-0 break-words font-medium">
                            {tr(EVENT_GROUPS[e.event_type.split(".")[0]] ?? e.event_type)} <code className="text-xs font-normal text-muted-foreground">{e.event_type}</code>
                          </span>
                          <span className="break-words">{e.actor ?? tr(ACTORS[e.actor_type] ?? e.actor_type)}</span>
                          <span className="min-w-0 break-words">{[pick(e, "zone"), pick(e, "device")].filter(Boolean).join(" · ")}</span>
                          <span className="break-words">{e.result}</span>
                        </summary>
                        <div className="mb-3 rounded-lg bg-muted/50 p-3">
                          {e.source_ip && (
                            <p className="mb-1 text-xs text-muted-foreground">
                              {tr("Address")}: {e.source_ip}
                            </p>
                          )}
                          <pre className="text-xs break-words whitespace-pre-wrap">{JSON.stringify(e.details, null, 2)}</pre>
                        </div>
                      </details>
                    </li>
                  ))}
                </ul>
                <PaginationBar page={page} totalPages={Math.max(1, Math.ceil(d.total / size))} totalItems={d.total} pageSize={size} onPageChange={setPage} onPageSizeChange={setSize} />
              </div>
            ) : (
              <Empty text="No entries for this filter." />
            )
          }
        </Load>
      </Card>
    </>
  );
}
