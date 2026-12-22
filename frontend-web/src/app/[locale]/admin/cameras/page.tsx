"use client";

import { Cctv, Loader2, Pencil, Plug, Plus, Trash2, TriangleAlert } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { CameraBadge } from "@/components/cameras";
import { Check, Confirm, Empty, Field, FormButtons, Load, useAction } from "@/components/common";
import { Bubble } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { CAMERA_REASONS } from "@/lib/labels";
import type { AdminCamera, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

interface List {
  items: AdminCamera[];
  limit: number;
  service: boolean;
}

export default function AdminCamerasPage() {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const format = useFormat();
  const cameras = useApi<List>("/admin/cameras", ["camera."], 30000);
  const [editing, setEditing] = useState<AdminCamera | "new" | null>(null);
  const [removing, setRemoving] = useState<AdminCamera | null>(null);
  const full = !!cameras.data && cameras.data.items.length >= cameras.data.limit;
  return (
    <>
      <PageHeader
        title="Cameras"
        subtitle="IP cameras with RTSP and H.264 video on your own network. Everyone who can sign in may watch them."
        icon={Cctv}
        action={
          <Button size="lg" onClick={() => setEditing("new")} disabled={!connected || full}>
            <Plus className="size-4" />
            {tr("Add camera")}
          </Button>
        }
      />
      <Load of={cameras}>
        {(d) => (
          <>
            {!d.service && (
              <p role="alert" className="mb-4 flex gap-2 rounded-lg border border-warning/20 bg-warning-soft px-4 py-3 text-sm font-medium text-warning">
                <TriangleAlert className="mt-0.5 size-4 shrink-0" />
                {tr("The camera service is not running on the server. The setup guide explains how to start it.")}
              </p>
            )}
            <Card>
              {d.items.length ? (
                <ul className="divide-y divide-border/70">
                  {d.items.map((c) => (
                    <li key={c.id} className="flex flex-wrap items-start justify-between gap-3.5 px-4 py-4 sm:px-5">
                      <Bubble icon={Cctv} />
                      <div className="min-w-0 flex-1 basis-60 space-y-1 text-sm">
                        <p className="flex flex-wrap items-center gap-2">
                          <span className="break-words font-bold">{pick(c)}</span>
                          {c.is_enabled ? <CameraBadge camera={c} /> : <Badge>{tr("Switched off")}</Badge>}
                        </p>
                        <p className="text-muted-foreground">{c.zone ? pick(c.zone) : tr("No zone")}</p>
                        <p className="break-all text-xs text-muted-foreground">{c.address}</p>
                        <p className="text-xs text-muted-foreground">
                          {tr("Last picture: {time}", { time: format.dateTime(c.last_seen_at) })}
                          {!c.alert_photos && ` · ${tr("No photos with alerts")}`}
                          {c.alert_photos && !c.telegram_photos && ` · ${tr("Photos not sent to Telegram")}`}
                        </p>
                        {c.online === false && c.reason && <p className="text-danger">{tr(CAMERA_REASONS[c.reason] ?? c.reason)}</p>}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          size="lg"
                          disabled={busy || !connected}
                          onClick={async () => {
                            await run(() => api(`/admin/cameras/${c.id}`, "PATCH", { is_enabled: !c.is_enabled }), tr("Saved."));
                            void cameras.reload();
                          }}
                        >
                          {c.is_enabled ? tr("Switch off") : tr("Switch on")}
                        </Button>
                        <Button variant="outline" size="lg" disabled={!connected} onClick={() => setEditing(c)}>
                          <Pencil className="size-4" />
                          {tr("Edit")}
                        </Button>
                        <Button variant="outline" size="lg" className="text-danger" disabled={!connected} onClick={() => setRemoving(c)}>
                          <Trash2 className="size-4" />
                          {tr("Remove")}
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty text="No cameras yet." icon={Cctv} />
              )}
            </Card>
            <p className="mt-3 text-xs text-muted-foreground">{tr("{count} of {limit} cameras", { count: d.items.length, limit: d.limit })}</p>
          </>
        )}
      </Load>
      {editing && <CameraDialog camera={editing === "new" ? null : editing} onClose={() => setEditing(null)} onDone={cameras.reload} />}
      <Confirm
        open={removing !== null}
        title="Remove camera"
        action="Remove"
        danger
        busy={busy}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          if (await run(() => api(`/admin/cameras/${removing?.id}`, "DELETE"), tr("Camera removed."))) void cameras.reload();
          setRemoving(null);
        }}
      >
        <p>{tr("Remove {name}? Its address and password are deleted. Photos of earlier alerts are kept.", { name: pick(removing) })}</p>
      </Confirm>
    </>
  );
}

type Result = { ok: boolean; reason: string | null; photo: string | null };

function CameraDialog({ camera, onClose, onDone }: { camera: AdminCamera | null; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { busy, run } = useAction();
  const zones = useApi<Zone[]>("/zones");
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [password, setPassword] = useState("");
  const [form, setForm] = useState({
    name_en: camera?.raw_name_en ?? "",
    name_km: camera?.raw_name_km ?? "",
    zone_id: camera?.zone?.id ?? "",
    address: camera?.address ?? "",
    address_small: camera?.address_small ?? "",
    username: camera?.username ?? "",
    alert_photos: camera?.alert_photos ?? true,
    telegram_photos: camera?.telegram_photos ?? true,
    sort_order: camera ? String(camera.sort_order) : "",
  });
  const set = (change: Partial<typeof form>) => setForm({ ...form, ...change });
  const connection = (change: Partial<typeof form>) => {
    set(change);
    setResult(null); // the last test was for another connection
  };
  // Without a new password the saved one stays, except when there is no user name any more
  const secret = password ? { password } : camera?.has_password && !form.username ? { password: "" } : {};
  const body = { ...form, zone_id: form.zone_id || null, address_small: form.address_small || null, sort_order: form.sort_order === "" ? null : Number(form.sort_order), ...secret };

  const test = async () => {
    setTesting(true);
    setResult(null);
    await run(async () => {
      const { address, address_small, username } = body;
      setResult(await api<Result>("/admin/cameras/test", "POST", { address, address_small, username, camera_id: camera?.id, ...secret }));
    });
    setTesting(false);
  };
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await run(() => (camera ? api(`/admin/cameras/${camera.id}`, "PATCH", body) : api("/admin/cameras", "POST", body)), tr("Saved."))) {
      onDone();
      onClose();
    }
  };
  return (
    <Modal open onClose={onClose} title={camera ? "Edit camera" : "Add camera"}>
      <form onSubmit={submit} className="space-y-4" autoComplete="off">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Name in English">
            <Input className="h-11" maxLength={80} value={form.name_en} onChange={(e) => set({ name_en: e.target.value })} />
          </Field>
          <Field label="Name in Khmer" hint="At least one name is needed. If one is empty, the other is shown.">
            <Input className="h-11" lang="km" maxLength={80} value={form.name_km} onChange={(e) => set({ name_km: e.target.value })} />
          </Field>
          <Field label="Zone" hint="Alerts of this zone take a photo. The camera is also shown on the page of the zone.">
            <Select value={form.zone_id} onChange={(e) => set({ zone_id: e.target.value })}>
              <option value="">{tr("No zone")}</option>
              {(zones.data ?? []).map((z) => (
                <option key={z.id} value={z.id}>
                  {pick(z)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Order" hint="Cameras with a low number come first. Empty: at the end.">
            <Input className="h-11" type="number" min={0} max={999} value={form.sort_order} onChange={(e) => set({ sort_order: e.target.value })} />
          </Field>
        </div>
        <Field label="Video address" hint="From the manual of the camera, for example rtsp://192.168.1.50:554/stream1. Do not put the password in it.">
          <Input className="h-11" required maxLength={300} inputMode="url" spellCheck={false} value={form.address} onChange={(e) => connection({ address: e.target.value })} />
        </Field>
        <Field label="Address of the small video (optional)" hint="A second, smaller stream of the same camera for lists and phones. It saves data.">
          <Input className="h-11" maxLength={300} inputMode="url" spellCheck={false} value={form.address_small} onChange={(e) => connection({ address_small: e.target.value })} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="User name of the camera">
            <Input className="h-11" maxLength={64} autoComplete="off" spellCheck={false} value={form.username} onChange={(e) => connection({ username: e.target.value })} />
          </Field>
          <Field label="Password of the camera" hint={camera?.has_password ? "A password is saved. Leave this empty to keep it." : undefined}>
            <Input
              className="h-11"
              type="password"
              maxLength={128}
              autoComplete="new-password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                setResult(null);
              }}
            />
          </Field>
        </div>
        <div>
          <Check label="Take a photo when an alert starts in its zone" checked={form.alert_photos} onChange={(alert_photos) => set({ alert_photos })} />
          <Check label="Send these photos to Telegram" checked={form.telegram_photos} disabled={!form.alert_photos} onChange={(telegram_photos) => set({ telegram_photos })} />
        </div>
        <div className="space-y-3 rounded-lg border border-border p-3">
          <Button type="button" variant="outline" size="lg" disabled={testing || busy || !form.address.trim()} onClick={() => void test()}>
            {testing ? <Loader2 className="size-4 animate-spin" /> : <Plug className="size-4" />}
            {tr("Test connection")}
          </Button>
          <div role="status" className="text-sm empty:hidden">
            {testing && <p className="text-muted-foreground">{tr("This takes up to 10 seconds.")}</p>}
            {result && !result.ok && <p className="font-medium text-danger">{tr(CAMERA_REASONS[result.reason ?? ""] ?? CAMERA_REASONS.no_picture)}</p>}
            {result?.photo && (
              <>
                <p className="mb-2 font-medium text-success">{tr("The camera works. This is its picture:")}</p>
                {/* eslint-disable-next-line @next/next/no-img-element -- a picture from memory, not a file of the site */}
                <img src={result.photo} alt={tr("Photo from the connection test")} className="w-full max-w-md rounded-lg" />
              </>
            )}
          </div>
        </div>
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !form.address.trim() || !(form.name_en.trim() || form.name_km.trim())}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
