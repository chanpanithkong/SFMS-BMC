"use client";

import { AlertTriangle, Cpu, Download, KeyRound, Pencil, Plus, ToggleRight, Trash2, Wrench } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Confirm, Empty, Field, FormButtons, Load, OnlineBadge, useAction } from "@/components/common";
import { MaintenanceDialog } from "@/components/hydro-dialogs";
import { type Firmware, FirmwareCard, newer } from "@/components/firmware";
import { Bubble, MoreMenu, PLACES } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { PartsDialog } from "@/components/node-parts";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { NODE_TYPES, REASONS } from "@/lib/labels";
import type { Device, Node, Zone, ZoneType } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

type AdminNode = Node & { raw_name_en: string | null; raw_name_km: string | null; children: Device[]; config_applied: boolean; last_update: { result: string; version: string; reason: string | null; ts: string } | null };
interface Credentials {
  username: string;
  password: string;
  topic_prefix: string;
}
type Zones = Pick<Zone, "id" | "name_en" | "name_km" | "type">[];
type Action = { kind: "edit" | "parts" | "rotate" | "remove" | "maintenance" | "update"; node: AdminNode };

const ZONE_OF: Record<string, ZoneType> = { hydroponic_node: "hydroponic", house_node: "house", poultry_node: "poultry", irrigation_node: "irrigation" };
const REJECTED: Record<string, string> = {
  malformed: msg("Not valid"),
  too_large: msg("Too large"),
  unknown_topic: msg("Unknown topic"),
  unknown_node: msg("Unknown device"),
};

export default function DevicesPage() {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const devices = useApi<{ items: AdminNode[]; rejected_messages: Record<string, number> }>("/admin/devices", ["device."], 30000);
  const zones = useApi<Zones>("/admin/zones");
  const firmware = useApi<Firmware[]>("/admin/firmware");
  const fileFor = (n?: AdminNode) => firmware.data?.find((f) => f.node_type === n?.type && newer(f.version, n.heartbeat.firmware));
  const [adding, setAdding] = useState(false);
  const [action, setAction] = useState<Action | null>(null);
  const [secret, setSecret] = useState<Credentials | null>(null);
  const zoneName = (id: string) => pick(zones.data?.find((z) => z.id === id));
  const close = () => setAction(null);

  return (
    <>
      <PageHeader
        title="Devices"
        subtitle="Each ESP32 node has its own MQTT login and can use only its own topics."
        icon={Cpu}
        action={
          <Button size="lg" onClick={() => setAdding(true)} disabled={!connected}>
            <Plus className="size-4" />
            {tr("Register device")}
          </Button>
        }
      />
      <Load of={devices}>
        {(d) => (
          <>
            {!d.items.length && <Empty text="No devices yet. Add a zone first, then register its device." />}
            <div className="grid gap-4 xl:grid-cols-2">
              {d.items.map((n) => {
                const weak = n.heartbeat.rssi !== undefined && n.heartbeat.rssi < -80;
                return (
                  <Card key={n.id} className="flex h-full flex-col p-4 sm:p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-3.5">
                        <Bubble icon={PLACES[ZONE_OF[n.type]]?.icon ?? Cpu} tone={PLACES[ZONE_OF[n.type]]?.tone} />
                        <div className="min-w-0">
                          <h2 className="break-words text-base font-bold">{pick(n)}</h2>
                          <p className="text-sm text-muted-foreground">
                            {tr(NODE_TYPES[n.type] ?? n.type)} · {zoneName(n.zone_id)}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {n.is_enabled ? <OnlineBadge online={n.online} /> : <Badge>{tr("Disabled")}</Badge>}
                        {n.is_enabled && !n.config_applied && <Badge tone="amber">{tr("Settings not yet confirmed")}</Badge>}
                        {(n.state.maintenance_sec ?? 0) > 0 && <Badge tone="amber">{tr("Maintenance mode")}</Badge>}
                        {n.online && n.state.update && <Badge tone="amber">{tr("Installing new firmware")}</Badge>}
                      </div>
                    </div>
                    <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 rounded-lg bg-foreground/[0.035] p-4 text-sm sm:grid-cols-3">
                      {[
                        [tr("Device ID"), <code key="u">{n.device_uid}</code>],
                        [tr("Last message"), format.seconds(n.last_seen_at)],
                        [tr("Firmware"), n.heartbeat.firmware ?? "–"],
                        [
                          tr("Wi-Fi signal"),
                          <span key="w" className="inline-flex flex-wrap items-center gap-1.5">
                            {n.heartbeat.rssi === undefined ? "–" : `${n.heartbeat.rssi} dBm`}
                            {weak && (
                              <Badge tone="amber">
                                <AlertTriangle className="size-3" />
                                {tr("Weak")}
                              </Badge>
                            )}
                          </span>,
                        ],
                        [tr("Running for"), n.heartbeat.uptime_sec === undefined ? "–" : format.duration(n.heartbeat.uptime_sec)],
                        [tr("Last restart"), n.heartbeat.restart_reason ? tr(REASONS[n.heartbeat.restart_reason] ?? n.heartbeat.restart_reason) : "–"],
                      ].map(([label, value], i) => (
                        <div key={i} className="min-w-0">
                          <dt className="text-xs text-muted-foreground">{label}</dt>
                          <dd className="break-words font-medium">{value}</dd>
                        </div>
                      ))}
                    </dl>
                    {n.last_update && (n.last_update.result === "failed" || n.last_update.result === "rolled_back") && (
                      <p className="mt-3 text-sm text-warning">
                        {tr("Firmware {version}", { version: n.last_update.version })}: {tr(REASONS[n.last_update.result])}. {tr(REASONS[n.last_update.reason ?? ""] ?? n.last_update.reason ?? "")} (
                        {format.seconds(n.last_update.ts)})
                      </p>
                    )}
                    <div className="mt-auto flex flex-wrap gap-2 pt-4">
                      {fileFor(n) && (
                        <Button size="lg" disabled={!connected || !n.online || !!n.state.update} onClick={() => setAction({ kind: "update", node: n })}>
                          <Download className="size-4" />
                          {tr("Install firmware {version}", { version: fileFor(n)!.version })}
                        </Button>
                      )}
                      <Button variant="outline" size="lg" disabled={!connected} onClick={() => setAction({ kind: "edit", node: n })}>
                        <Pencil className="size-4" />
                        {tr("Edit")}
                      </Button>
                      {n.type !== "hydroponic_node" && (
                        <Button variant="outline" size="lg" disabled={!connected} onClick={() => setAction({ kind: "parts", node: n })}>
                          <ToggleRight className="size-4" />
                          {tr("Sensors and outputs")}
                        </Button>
                      )}
                      <div className="ml-auto">
                        <MoreMenu
                          name={pick(n)}
                          items={[
                            { label: msg("Maintenance"), icon: Wrench, disabled: !connected || !n.online, onClick: () => setAction({ kind: "maintenance", node: n }) },
                            { label: msg("New MQTT password"), icon: KeyRound, disabled: !connected, onClick: () => setAction({ kind: "rotate", node: n }) },
                            { label: msg("Remove"), icon: Trash2, danger: true, disabled: !connected, onClick: () => setAction({ kind: "remove", node: n }) },
                          ]}
                        />
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
            <p className="mt-5 text-sm text-muted-foreground">
              {tr("MQTT messages refused since the last server start")}:{" "}
              {Object.entries(d.rejected_messages)
                .map(([k, n]) => `${tr(REJECTED[k] ?? k)} ${n}`)
                .join(", ") || "0"}
            </p>
            <FirmwareCard firmware={firmware} />
          </>
        )}
      </Load>

      {adding && (
        <RegisterDialog
          zones={zones.data ?? []}
          onClose={() => setAdding(false)}
          onDone={(mqtt) => {
            setAdding(false);
            setSecret(mqtt);
            void devices.reload();
          }}
        />
      )}
      {action?.kind === "edit" && <EditDialog node={action.node} zones={zones.data ?? []} onClose={close} onDone={devices.reload} />}
      {action?.kind === "parts" && <PartsDialog node={devices.data?.items.find((n) => n.id === action.node.id) ?? action.node} onClose={close} onDone={devices.reload} />}
      {action?.kind === "maintenance" && (
        <MaintenanceDialog
          deviceId={action.node.id}
          name={`${zoneName(action.node.zone_id)} · ${pick(action.node)}`}
          active={(action.node.state.maintenance_sec ?? 0) > 0}
          onClose={close}
          onDone={devices.reload}
        />
      )}
      <Confirm
        open={action?.kind === "rotate"}
        title="New MQTT password"
        action="Create password"
        busy={busy}
        onClose={close}
        onConfirm={async () => {
          await run(async () => setSecret((await api<{ mqtt: Credentials }>(`/admin/devices/${action?.node.id}/rotate-credentials`, "POST")).mqtt));
          close();
        }}
      >
        <p>{tr("{name} is disconnected at once and stays offline until it has the new password.", { name: pick(action?.node) })}</p>
      </Confirm>
      <Confirm
        open={action?.kind === "update"}
        title="Install firmware"
        action="Install"
        busy={busy}
        onClose={close}
        onConfirm={async () => {
          if (await run(() => api(`/admin/devices/${action?.node.id}/firmware`, "POST"), tr("The device loads the new firmware now. This takes some minutes."))) void devices.reload();
          close();
        }}
      >
        <p>{tr("{name} restarts during the installation. Dosing and strong appliances stay off until the new version has passed its check. Keep the power on.", { name: pick(action?.node) })}</p>
      </Confirm>
      <Confirm
        open={action?.kind === "remove"}
        title="Remove device"
        action="Remove"
        danger
        busy={busy}
        onClose={close}
        onConfirm={async () => {
          if (await run(() => api(`/admin/devices/${action?.node.id}`, "DELETE"), tr("Device removed."))) void devices.reload();
          close();
        }}
      >
        <p>{tr("{name} loses its MQTT login. Its history is kept, and its ID can be used for a new device.", { name: pick(action?.node) })}</p>
      </Confirm>
      <Modal open={secret !== null} onClose={() => setSecret(null)} title="MQTT login of the device" maxWidth="max-w-lg">
        {secret && (
          <div className="space-y-4 text-sm">
            <p className="font-medium text-warning">{tr("The password is shown only once. Copy it to the device now.")}</p>
            <dl className="space-y-2 rounded-lg border border-border bg-muted/40 p-4">
              {[
                [tr("Username"), secret.username],
                [tr("Password"), secret.password],
                [tr("Topics"), `${secret.topic_prefix}#`],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="text-xs text-muted-foreground">{k}</dt>
                  <dd className="font-mono break-all select-all">{v}</dd>
                </div>
              ))}
            </dl>
            <FormButtons>
              <Button size="lg" onClick={() => setSecret(null)}>
                {tr("I have copied it")}
              </Button>
            </FormButtons>
          </div>
        )}
      </Modal>
    </>
  );
}

function RegisterDialog({ zones, onClose, onDone }: { zones: Zones; onClose: () => void; onDone: (mqtt: Credentials) => void }) {
  const { tr, pick } = useAuth();
  const { busy, run } = useAction();
  const [form, setForm] = useState({ device_uid: "", type: "hydroponic_node", zone_id: "", name_en: "", name_km: "" });
  const fitting = zones.filter((z) => z.type === ZONE_OF[form.type]);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await run(async () => onDone((await api<{ mqtt: Credentials }>("/admin/devices", "POST", form)).mqtt));
  };
  return (
    <Modal open onClose={onClose} title="Register device" maxWidth="max-w-xl">
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label="Device ID" hint="3 to 32 small letters, digits and hyphens, for example hydro-1.">
          <Input className="h-11" autoCapitalize="none" required pattern="[a-z0-9][a-z0-9\-]{2,31}" value={form.device_uid} onChange={(e) => setForm({ ...form, device_uid: e.target.value })} />
        </Field>
        <Field label="Type">
          <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value, zone_id: "" })}>
            {Object.entries(NODE_TYPES).map(([k, v]) => (
              <option key={k} value={k}>
                {tr(v)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Name in English">
          <Input className="h-11" maxLength={80} value={form.name_en} onChange={(e) => setForm({ ...form, name_en: e.target.value })} />
        </Field>
        <Field label="Name in Khmer">
          <Input className="h-11" lang="km" maxLength={80} value={form.name_km} onChange={(e) => setForm({ ...form, name_km: e.target.value })} />
        </Field>
        <Field label="Zone" hint={fitting.length ? undefined : "There is no zone of this type yet."} className="sm:col-span-2">
          <Select value={form.zone_id} onChange={(e) => setForm({ ...form, zone_id: e.target.value })}>
            <option value="">{tr("Choose a zone")}</option>
            {fitting.map((z) => (
              <option key={z.id} value={z.id}>
                {pick(z)}
              </option>
            ))}
          </Select>
        </Field>
        <div className="sm:col-span-2">
          <FormButtons>
            <Button type="button" variant="outline" size="lg" onClick={onClose}>
              {tr("Cancel")}
            </Button>
            <Button type="submit" size="lg" disabled={busy || !form.zone_id || !(form.name_en.trim() || form.name_km.trim())}>
              {tr("Register device")}
            </Button>
          </FormButtons>
        </div>
      </form>
    </Modal>
  );
}

function EditDialog({ node, zones, onClose, onDone }: { node: AdminNode; zones: Zones; onClose: () => void; onDone: () => void }) {
  const { tr, pick, errorText } = useAuth();
  const { notify } = useLive();
  const [names, setNames] = useState({ name_en: node.raw_name_en ?? "", name_km: node.raw_name_km ?? "" });
  const [zone, setZone] = useState(node.zone_id);
  const [enabled, setEnabled] = useState(node.is_enabled);
  const [parts, setParts] = useState(node.children);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    const changed = parts.filter((p, i) => p.channel !== node.children[i].channel || p.is_enabled !== node.children[i].is_enabled);
    try {
      await api(`/admin/devices/${node.id}`, "PATCH", {
        ...names,
        ...(zone !== node.zone_id && { zone_id: zone }),
        ...(enabled !== node.is_enabled && { is_enabled: enabled }),
        parts: changed.map((p) => ({ id: p.id, channel: p.channel, is_enabled: p.is_enabled })),
      });
      notify(tr("Saved."));
      onDone();
      onClose();
    } catch (err) {
      setErrors((err as { details?: Record<string, string> }).details ?? {});
      notify(errorText(err), false);
      setBusy(false);
    }
  };
  const change = (id: string, patch: Partial<Device>) => setParts(parts.map((p) => (p.id === id ? { ...p, ...patch } : p)));
  return (
    <Modal open onClose={onClose} title="Edit device" maxWidth="max-w-3xl">
      <form onSubmit={submit} className="space-y-5 text-sm">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Name in English">
            <Input className="h-11" maxLength={80} value={names.name_en} onChange={(e) => setNames({ ...names, name_en: e.target.value })} />
          </Field>
          <Field label="Name in Khmer">
            <Input className="h-11" lang="km" maxLength={80} value={names.name_km} onChange={(e) => setNames({ ...names, name_km: e.target.value })} />
          </Field>
          <Field label="Zone">
            <Select value={zone} onChange={(e) => setZone(e.target.value)}>
              {zones
                .filter((z) => z.type === ZONE_OF[node.type])
                .map((z) => (
                  <option key={z.id} value={z.id}>
                    {pick(z)}
                  </option>
                ))}
            </Select>
          </Field>
          <div className="self-end">
            <Check label="Device may connect" checked={enabled} onChange={setEnabled} />
          </div>
        </div>
        {node.type === "hydroponic_node" && parts.length > 0 && (
          <fieldset>
            <legend className="text-base font-semibold">{tr("Sensors and outputs")}</legend>
            <p className="mb-3 text-muted-foreground">{tr("The channel is the pin of the ESP32 (gpio), of the output board (exp) or of the analogue board (adc).")}</p>
            <ul className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
              {parts.map((p) => (
                <li key={p.id} className="grid grid-cols-[1fr_6.5rem] items-center gap-x-3">
                  <label className="flex min-h-11 cursor-pointer items-center gap-3">
                    <input type="checkbox" checked={p.is_enabled} onChange={(e) => change(p.id, { is_enabled: e.target.checked })} />
                    <span className="min-w-0 break-words">{pick(p)}</span>
                  </label>
                  <Input
                    className="h-10 font-mono"
                    aria-label={tr("Channel of {name}", { name: pick(p) })}
                    aria-invalid={!!errors[p.id]}
                    required
                    pattern="(gpio|exp|adc)[0-9]{1,2}"
                    value={p.channel ?? ""}
                    onChange={(e) => change(p.id, { channel: e.target.value })}
                  />
                  {errors[p.id] && <p className="col-span-2 text-xs text-danger">{tr("This channel is already used or cannot be used here.")}</p>}
                </li>
              ))}
            </ul>
          </fieldset>
        )}
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !(names.name_en.trim() || names.name_km.trim())}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
