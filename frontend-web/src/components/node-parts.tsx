"use client";

import { ArrowLeft, Pencil, Plus, Trash2 } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Confirm, Empty, Field, FormButtons, useAction } from "@/components/common";
import { useLive } from "@/components/live";
import { Badge, Button, Input, Modal, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { IRRIGATION_PARTS, OUTPUT_TYPES, PART_TYPES } from "@/lib/labels";
import type { Device } from "@/lib/types";

interface PartNode {
  id: string;
  type: string;
  name_en: string;
  name_km: string;
  children: Device[];
}

/** Sensors and outputs of a house, coop or irrigation node: names, pins and limits (FR-ADMIN-03, FR-IRR-22). */
export function PartsDialog({ node, onClose, onDone }: { node: PartNode; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { busy, run } = useAction();
  const [editing, setEditing] = useState<Device | "new" | null>(null);
  const [removing, setRemoving] = useState<Device | null>(null);
  const own = node.type === "house_node" || node.type === "irrigation_node"; // the admin chooses the parts

  if (editing) return <PartForm node={node} part={editing === "new" ? null : editing} onBack={() => setEditing(null)} onClose={onClose} onDone={onDone} />;
  if (removing)
    return (
      <Confirm
        open
        title="Remove output"
        action="Remove"
        danger
        busy={busy}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          if (await run(() => api(`/admin/devices/${node.id}/parts/${removing.id}`, "DELETE"), tr("Output removed."))) onDone();
          setRemoving(null);
        }}
      >
        <p>{tr("{name} is switched off and removed, together with its schedules. Its history is kept.", { name: pick(removing) })}</p>
      </Confirm>
    );
  return (
    <Modal open onClose={onClose} title="Sensors and outputs" maxWidth="max-w-2xl">
      <p className="mb-3 text-sm">
        {tr("Device")}: <b>{pick(node)}</b>
      </p>
      {node.children.length ? (
        <ul className="divide-y divide-border rounded-lg border border-border text-sm">
          {node.children.map((p) => (
            <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
              <div className="min-w-0">
                <p className="break-words font-medium">{pick(p)}</p>
                <p className="flex flex-wrap items-center gap-2 text-muted-foreground">
                  {tr(PART_TYPES[p.type] ?? p.type)} <code>{p.channel}</code>
                  {!p.is_enabled && <Badge>{tr("Disabled")}</Badge>}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" size="lg" onClick={() => setEditing(p)}>
                  <Pencil className="size-4" />
                  {tr("Edit")}
                </Button>
                {own && (
                  <Button variant="outline" size="lg" className="text-danger" aria-label={tr("Remove {name}", { name: pick(p) })} onClick={() => setRemoving(p)}>
                    <Trash2 className="size-4" />
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <Empty text="No outputs yet." />
      )}
      <FormButtons>
        <Button variant="outline" size="lg" onClick={onClose}>
          {tr("Close")}
        </Button>
        {own && (
          <Button size="lg" onClick={() => setEditing("new")}>
            <Plus className="size-4" />
            {tr(node.type === "irrigation_node" ? "Add a part" : "Add output")}
          </Button>
        )}
      </FormButtons>
    </Modal>
  );
}

function PartForm({ node, part, onBack, onClose, onDone }: { node: PartNode; part: Device | null; onBack: () => void; onClose: () => void; onDone: () => void }) {
  const { tr, errorText } = useAuth();
  const { connected, notify } = useLive();
  const house = node.type === "house_node";
  const garden = node.type === "irrigation_node";
  const [form, setForm] = useState({
    type: part?.type ?? (garden ? "bed" : "lamp"),
    name_en: part?.name_en ?? "",
    name_km: part?.name_km ?? "",
    channel: part?.channel ?? "",
    button: part?.button ?? "",
    restore_last: part?.restore_last ?? false,
    is_enabled: part?.is_enabled ?? true,
    minutes: String((part?.max_runtime_sec ?? 3600) / 60),
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (patch: Partial<typeof form>) => setForm({ ...form, ...patch });
  const strong = form.type === "appliance";
  const fixed = part?.channel === "i2c";

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = {
      name_en: form.name_en,
      name_km: form.name_km,
      channel: form.channel,
      ...(house && strong && { max_runtime_sec: Math.round(Number(form.minutes) * 60) }),
      ...(house && !strong && { restore_last: form.restore_last, button: form.button || null }),
    };
    try {
      if (part) await api(`/admin/devices/${node.id}`, "PATCH", { parts: [{ id: part.id, ...body, is_enabled: form.is_enabled }] });
      else await api(`/admin/devices/${node.id}/parts`, "POST", { type: form.type, ...body });
      notify(tr("Saved."));
      onDone();
      onBack();
    } catch (err) {
      const details = Object.values((err as { details?: Record<string, string> | null }).details ?? {});
      setError([errorText(err), ...details].join(" · "));
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={part ? "Edit sensor or output" : garden ? "Add a part" : "Add output"} maxWidth="max-w-xl">
      <form onSubmit={submit} className="space-y-4 text-sm">
        <div className="grid gap-4 sm:grid-cols-2">
          {!part && garden && (
            <Field label="Type" className="sm:col-span-2" hint={IRRIGATION_PARTS[form.type]?.hint}>
              <Select value={form.type} onChange={(e) => set({ type: e.target.value })}>
                {Object.entries(IRRIGATION_PARTS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {tr(v.label)}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          {!part && !garden && (
            <Field label="Type" className="sm:col-span-2" hint="Choose strong appliance for everything that heats: cooker, kettle, iron.">
              <Select value={form.type} onChange={(e) => set({ type: e.target.value })}>
                {Object.entries(OUTPUT_TYPES).map(([k, v]) => (
                  <option key={k} value={k}>
                    {tr(v)}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Field label="Name in English">
            <Input className="h-11" maxLength={80} value={form.name_en} onChange={(e) => set({ name_en: e.target.value })} />
          </Field>
          <Field label="Name in Khmer">
            <Input className="h-11" lang="km" maxLength={80} value={form.name_km} onChange={(e) => set({ name_km: e.target.value })} />
          </Field>
          <Field label="Channel" hint={fixed ? "The air sensor always uses the I2C pins gpio21 and gpio22." : "Pin of the ESP32, for example gpio23."}>
            <Input className="h-11 font-mono" required disabled={fixed} autoCapitalize="none" pattern={fixed ? undefined : "(gpio|exp|adc)[0-9]{1,2}"} value={form.channel} onChange={(e) => set({ channel: e.target.value })} />
          </Field>
          {house && strong && (
            <Field label="Longest runtime (minutes)" hint="1 to 120 minutes. The device switches off by itself.">
              <Input className="h-11" type="number" inputMode="numeric" required min={1} max={120} value={form.minutes} onChange={(e) => set({ minutes: e.target.value })} />
            </Field>
          )}
          {house && !strong && (
            <Field label="Push-button (optional)" hint="Pin of a wall button, for example gpio32. It works without Wi-Fi.">
              <Input className="h-11 font-mono" autoCapitalize="none" pattern="gpio[0-9]{1,2}" value={form.button} onChange={(e) => set({ button: e.target.value })} />
            </Field>
          )}
        </div>
        {house && !strong && <Check label="After a power cut, return to the last state" checked={form.restore_last} onChange={(restore_last) => set({ restore_last })} />}
        {part && <Check label="In use" checked={form.is_enabled} onChange={(is_enabled) => set({ is_enabled })} />}
        {error && (
          <p role="alert" className="rounded-lg border border-danger/20 bg-danger-soft px-3 py-2 text-danger">
            {error}
          </p>
        )}
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onBack}>
            <ArrowLeft className="size-4" />
            {tr("Back")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || !connected || !(form.name_en.trim() || form.name_km.trim())}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
