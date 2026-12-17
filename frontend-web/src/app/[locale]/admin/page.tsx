"use client";

import { BellRing, Cpu, Gauge, HardDrive } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { HealthBadge, Load, OnlineBadge } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, PageHeader, Section, StatCard } from "@/components/ui";
import { Link } from "@/i18n/routing";
import { HEALTH } from "@/lib/labels";
import type { Health, Node, Paged } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export default function OverviewPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const devices = useApi<{ items: Node[] }>("/admin/devices", ["device."]);
  const critical = useApi<Paged<unknown>>("/alerts?severity=critical&page_size=1", ["alert."]);
  const warning = useApi<Paged<unknown>>("/alerts?severity=warning&page_size=1", ["alert."]);
  const health = useApi<Health>("/admin/system/health", undefined, 30000);
  const nodes = (devices.data?.items ?? []).filter((n) => n.is_enabled);
  const online = nodes.filter((n) => n.online).length;
  const items = health.data ? [...Object.entries(health.data.host), ...Object.entries(health.data.services)] : [];
  const bad = items.filter(([, i]) => i.status === "warning" || i.status === "critical").length + (health.data?.backup.status === "critical" ? 1 : 0);

  return (
    <>
      <PageHeader title="Overview" subtitle="Devices, alerts and the server at a glance." icon={Gauge} />
      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        <StatCard label="Devices online" value={devices.data ? `${online} / ${nodes.length}` : "–"} icon={<Cpu className="size-4" />} accent={online < nodes.length ? "danger" : "success"} />
        <StatCard
          label="Active alerts"
          value={critical.data && warning.data ? critical.data.total + warning.data.total : "–"}
          subvalue={tr("Critical: {critical}, warning: {warning}", { critical: critical.data?.total ?? 0, warning: warning.data?.total ?? 0 })}
          icon={<BellRing className="size-4" />}
          accent={critical.data?.total ? "danger" : warning.data?.total ? "warning" : "success"}
        />
        <StatCard label="Server items that need attention" value={health.data ? bad : "–"} icon={<HardDrive className="size-4" />} accent={bad ? "warning" : "success"} />
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section title="Devices" actions={<Link href="/admin/devices" className="text-sm font-medium text-primary hover:underline">{tr("Manage")}</Link>}>
          <Load of={devices}>
            {() => (
              <ul className="divide-y divide-border text-sm">
                {nodes.map((n) => (
                  <li key={n.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                    <span className="min-w-0 break-words font-medium">{pick(n)}</span>
                    <span className="flex flex-wrap items-center gap-2 text-muted-foreground">
                      {format.seconds(n.last_seen_at)}
                      <OnlineBadge online={n.online} />
                    </span>
                  </li>
                ))}
                {!nodes.length && <li className="py-6 text-center text-muted-foreground">{tr("No devices yet.")}</li>}
              </ul>
            )}
          </Load>
        </Section>
        <Section title="Server" actions={<Link href="/admin/system" className="text-sm font-medium text-primary hover:underline">{tr("Details")}</Link>}>
          <Load of={health}>
            {(h) => (
              <ul className="divide-y divide-border text-sm">
                {items.map(([k, i]) => (
                  <li key={k} className="flex items-center justify-between gap-2 py-2">
                    <span>{tr(HEALTH[k])}</span>
                    <HealthBadge status={i.status} />
                  </li>
                ))}
                <li className="flex items-center justify-between gap-2 py-2">
                  <span>{tr("Last backup")}</span>
                  {h.backup.finished_at ? <HealthBadge status={h.backup.status} /> : <Badge tone="rose">{tr("No backup found")}</Badge>}
                </li>
              </ul>
            )}
          </Load>
        </Section>
      </div>
    </>
  );
}
