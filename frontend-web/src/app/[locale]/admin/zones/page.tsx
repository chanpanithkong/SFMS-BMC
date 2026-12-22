"use client";

import { MapPinned, Pencil, Plus, Trash2 } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Confirm, Empty, Field, FormButtons, Load, useAction } from "@/components/common";
import { Bubble, PLACES } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { ZONE_TYPES } from "@/lib/labels";
import type { Named, ZoneType } from "@/lib/types";

interface AdminZone extends Named {
  id: string;
  type: ZoneType;
  raw_name_en: string | null;
  raw_name_km: string | null;
  device_count: number;
  camera_count: number;
}

export default function ZonesPage() {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const zones = useApi<AdminZone[]>("/admin/zones");
  const [editing, setEditing] = useState<AdminZone | "new" | null>(null);
  const [removing, setRemoving] = useState<AdminZone | null>(null);
  return (
    <>
      <PageHeader
        title="Zones"
        subtitle="A zone is one place or one reservoir. A hydroponic zone has exactly one device."
        icon={MapPinned}
        action={
          <Button size="lg" onClick={() => setEditing("new")} disabled={!connected}>
            <Plus className="size-4" />
            {tr("Add zone")}
          </Button>
        }
      />
      <Card>
        <Load of={zones}>
          {(all) =>
            all.length ? (
              <ul className="divide-y divide-border/70">
                {all.map((z) => (
                  <li key={z.id} className="flex flex-wrap items-center justify-between gap-3.5 px-4 py-4 sm:px-5">
                    <Bubble icon={PLACES[z.type].icon} tone={PLACES[z.type].tone} />
                    <div className="min-w-0 flex-1 basis-40 text-sm">
                      <p className="break-words font-bold">{pick(z)}</p>
                      <p className="text-muted-foreground">
                        {tr(ZONE_TYPES[z.type])} · {tr("Devices: {count}", { count: z.device_count })}
                        {z.camera_count > 0 && ` · ${tr("Cameras: {count}", { count: z.camera_count })}`}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="outline" size="lg" disabled={!connected} onClick={() => setEditing(z)}>
                        <Pencil className="size-4" />
                        {tr("Edit")}
                      </Button>
                      <Button variant="outline" size="lg" className="text-danger" disabled={!connected || z.device_count > 0 || z.camera_count > 0} onClick={() => setRemoving(z)}>
                        <Trash2 className="size-4" />
                        {tr("Remove")}
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty text="No zones yet." />
            )
          }
        </Load>
      </Card>
      {editing && <ZoneDialog zone={editing === "new" ? null : editing} onClose={() => setEditing(null)} onDone={zones.reload} />}
      <Confirm
        open={removing !== null}
        title="Remove zone"
        action="Remove"
        danger
        busy={busy}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          if (await run(() => api(`/admin/zones/${removing?.id}`, "DELETE"), tr("Zone removed."))) void zones.reload();
          setRemoving(null);
        }}
      >
        <p>{tr("Remove {name}? Its history is kept.", { name: pick(removing) })}</p>
      </Confirm>
    </>
  );
}

function ZoneDialog({ zone, onClose, onDone }: { zone: AdminZone | null; onClose: () => void; onDone: () => void }) {
  const { tr } = useAuth();
  const { busy, run } = useAction();
  const [form, setForm] = useState({ name_en: zone?.raw_name_en ?? "", name_km: zone?.raw_name_km ?? "", type: zone?.type ?? ("hydroponic" as ZoneType) });
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await run(() => (zone ? api(`/admin/zones/${zone.id}`, "PATCH", form) : api("/admin/zones", "POST", form)), tr("Saved."))) {
      onDone();
      onClose();
    }
  };
  return (
    <Modal open onClose={onClose} title={zone ? "Edit zone" : "Add zone"} maxWidth="max-w-md">
      <form onSubmit={submit} className="space-y-4">
        <Field label="Name in English">
          <Input className="h-11" maxLength={80} value={form.name_en} onChange={(e) => setForm({ ...form, name_en: e.target.value })} />
        </Field>
        <Field label="Name in Khmer" hint="At least one name is needed. If one is empty, the other is shown.">
          <Input className="h-11" lang="km" maxLength={80} value={form.name_km} onChange={(e) => setForm({ ...form, name_km: e.target.value })} />
        </Field>
        <Field label="Type" hint={zone?.device_count ? "The type cannot change while the zone has a device." : undefined}>
          <Select value={form.type} disabled={!!zone?.device_count} onChange={(e) => setForm({ ...form, type: e.target.value as ZoneType })}>
            {Object.entries(ZONE_TYPES).map(([k, v]) => (
              <option key={k} value={k}>
                {tr(v)}
              </option>
            ))}
          </Select>
        </Field>
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !(form.name_en.trim() || form.name_km.trim())}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
