"use client";

import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { apiFetch } from "@/lib/api";
import { Badge, Card, Input, PageHeader, PaginationBar, Th, usePagination } from "@/components/ui";

interface Log {
  id: string;
  role_code?: string;
  client_ip?: string;
  endpoint?: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  reason?: string;
  created_at: string;
}

export default function AuditLogsPage() {
  const { tr } = useAuth();
  const [rows, setRows] = useState<Log[]>([]);
  const [q, setQ] = useState("");
  const filtered = rows.filter((r) => [r.action, r.entity_type, r.entity_id, r.role_code, r.endpoint].join(" ").toLowerCase().includes(q.toLowerCase()));
  const pager = usePagination(filtered, 20);

  useEffect(() => {
    apiFetch<Log[]>("/audit-logs").then(setRows).catch(() => setRows([]));
  }, []);

  return (
    <div className="space-y-5">
      <PageHeader title={tr("Audit Log")} subtitle={tr("Append-only record of every create, update, approval and deletion")} />
      <Card className="p-4">
        <Input className="mb-4 max-w-md" placeholder="Filter by action, entity, role or endpoint..." value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs font-semibold uppercase text-muted-foreground">
                <Th sortKey="created_at" pager={pager}>{tr("Time")}</Th>
                <Th sortKey="action" pager={pager}>{tr("Action")}</Th>
                <Th sortKey="entity_type" pager={pager}>{tr("Entity")}</Th>
                <Th sortKey="role_code" pager={pager}>{tr("Role")}</Th>
                <Th>{tr("Endpoint")}</Th>
                <Th>{tr("IP")}</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {pager.pagedItems.map((l) => (
                <tr key={l.id}>
                  <td className="px-2 py-2 text-xs tabular-nums">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="px-2 py-2"><Badge tone="indigo">{l.action}</Badge></td>
                  <td className="px-2 py-2 text-xs">{l.entity_type} <span className="font-mono text-muted-foreground">{l.entity_id?.slice(0, 8)}</span></td>
                  <td className="px-2 py-2 text-xs">{l.role_code}</td>
                  <td className="px-2 py-2 font-mono text-xs">{l.endpoint}</td>
                  <td className="px-2 py-2 font-mono text-xs">{l.client_ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationBar page={pager.page} totalPages={pager.totalPages} totalItems={pager.totalItems} pageSize={pager.pageSize} onPageChange={pager.setPage} onPageSizeChange={pager.setPageSize} />
      </Card>
    </div>
  );
}
