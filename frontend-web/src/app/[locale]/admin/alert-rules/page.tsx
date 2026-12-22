"use client";

import { Pencil, Plus, Send, SlidersHorizontal, Trash2 } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Confirm, Field, FormButtons, Load, SeverityBadge, useAction } from "@/components/common";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, cn, Input, Modal, PageHeader, Select } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { METRICS, ROLE_NAMES, SEVERITIES } from "@/lib/labels";
import type { Named, Severity, Zone } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

interface Recipients {
  roles: string[];
  user_ids: string[];
  groups: boolean;
}
interface Rule extends Named {
  id: string;
  code: string | null;
  metric: string;
  unit: string;
  operator: string | null;
  threshold: number | null;
  threshold_from_zone: boolean;
  clear_margin: number;
  hold_sec: number;
  severity: Severity;
  cooldown_sec: number;
  recipients: Recipients;
  zone_id: string | null;
  is_builtin: boolean;
  is_enabled: boolean;
}
interface Person {
  id: string;
  username: string;
  display_name: string;
}

const OPERATORS: Record<string, string> = { ">": msg("above"), ">=": msg("at or above"), "<": msg("below"), "<=": msg("at or below") };

export default function AlertRulesPage() {
  const { tr, pick } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const rules = useApi<Rule[]>("/admin/alert-rules");
  const zones = useApi<Zone[]>("/zones");
  const users = useApi<Person[]>("/admin/users");
  const [editing, setEditing] = useState<Rule | "new" | null>(null);
  const [removing, setRemoving] = useState<Rule | null>(null);

  const condition = (r: Rule) => {
    if (!r.operator) return tr("Reported by the device or the server");
    const limit = r.threshold_from_zone ? tr("the limit of the zone") : `${r.threshold} ${r.unit}`;
    return tr("{metric} {operator} {limit}", { metric: tr(METRICS[r.metric] ?? r.metric), operator: tr(OPERATORS[r.operator]), limit });
  };

  return (
    <>
      <PageHeader
        title="Alert rules"
        subtitle="Built-in rules protect the plants and the server. They can be adjusted but not deleted."
        icon={SlidersHorizontal}
        action={
          <Button size="lg" onClick={() => setEditing("new")} disabled={!connected}>
            <Plus className="size-4" />
            {tr("Add rule")}
          </Button>
        }
      />
      <Card>
        <Load of={rules}>
          {(all) => (
            <ul className="divide-y divide-border/70">
              {all.map((r) => (
                <li key={r.id} className={cn("flex flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-5", !r.is_enabled && "bg-foreground/[0.03]")}>
                  <div className="min-w-0 flex-1 basis-64 space-y-1 text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold">{pick(r)}</span>
                      <SeverityBadge severity={r.severity} />
                      {!r.is_enabled && <Badge>{tr("Off")}</Badge>}
                      {!r.is_builtin && <Badge tone="blue">{tr("Own rule")}</Badge>}
                    </div>
                    <p className="text-muted-foreground">
                      {[
                        condition(r),
                        r.zone_id && pick(zones.data?.find((z) => z.id === r.zone_id)),
                        r.hold_sec > 0 && tr("for {time}", { time: format.duration(r.hold_sec) }),
                        tr("repeated every {time}", { time: format.duration(r.cooldown_sec) }),
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="lg" disabled={busy || !connected} onClick={() => void run(() => api(`/admin/alert-rules/${r.id}/test`, "POST"), tr("Test message sent to Telegram."))}>
                      <Send className="size-4" />
                      {tr("Test")}
                    </Button>
                    <Button variant="outline" size="lg" disabled={!connected} onClick={() => setEditing(r)}>
                      <Pencil className="size-4" />
                      {tr("Edit")}
                    </Button>
                    {!r.is_builtin && (
                      <Button variant="outline" size="lg" className="text-danger" disabled={!connected} aria-label={tr("Remove")} onClick={() => setRemoving(r)}>
                        <Trash2 className="size-4" />
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Load>
      </Card>
      {editing && <RuleDialog rule={editing === "new" ? null : editing} zones={zones.data ?? []} users={users.data ?? []} onClose={() => setEditing(null)} onDone={rules.reload} />}
      <Confirm
        open={removing !== null}
        title="Remove rule"
        action="Remove"
        danger
        busy={busy}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          if (await run(() => api(`/admin/alert-rules/${removing?.id}`, "DELETE"), tr("Rule removed."))) void rules.reload();
          setRemoving(null);
        }}
      >
        <p>{tr("Remove the rule {name}?", { name: pick(removing) })}</p>
      </Confirm>
    </>
  );
}

function RuleDialog({ rule, zones, users, onClose, onDone }: { rule: Rule | null; zones: Zone[]; users: Person[]; onClose: () => void; onDone: () => void }) {
  const { tr, pick } = useAuth();
  const { busy, run } = useAction();
  const own = !rule?.is_builtin;
  const [form, setForm] = useState({
    name_en: rule?.name_en ?? "",
    name_km: rule?.name_km ?? "",
    metric: rule?.metric ?? "ph",
    operator: rule?.operator ?? ">",
    threshold: rule?.threshold ?? 0,
    clear_margin: rule?.clear_margin ?? 0,
    hold_sec: rule?.hold_sec ?? 60,
    severity: rule?.severity ?? ("warning" as Severity),
    cooldown_sec: rule?.cooldown_sec ?? 1800,
    zone_id: rule?.zone_id ?? "",
    is_enabled: rule?.is_enabled ?? true,
    recipients: rule?.recipients ?? { roles: ["admin", "user"], user_ids: [], groups: true },
  });
  const set = (patch: Partial<typeof form>) => setForm({ ...form, ...patch });
  const recipients = form.recipients;
  const toggle = (list: string[], item: string, on: boolean) => (on ? [...list, item] : list.filter((x) => x !== item));
  const thresholdFixed = !!rule && (rule.operator === null || rule.threshold_from_zone);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const { metric, zone_id, ...common } = form;
    const body = rule ? common : { ...common, metric, zone_id: zone_id || null };
    if (await run(() => (rule ? api(`/admin/alert-rules/${rule.id}`, "PATCH", body) : api("/admin/alert-rules", "POST", body)), tr("Saved."))) {
      onDone();
      onClose();
    }
  };

  const numberField = (key: "threshold" | "clear_margin" | "hold_sec" | "cooldown_sec", label: string, hint?: string, min?: number, max?: number) => (
    <Field label={label} hint={hint}>
      <Input className="h-11" type="number" inputMode="decimal" required step={key.endsWith("sec") ? 1 : 0.01} min={min} max={max} value={form[key]} onChange={(e) => set({ [key]: Number(e.target.value) })} />
    </Field>
  );

  return (
    <Modal open onClose={onClose} title={rule ? "Edit rule" : "Add rule"}>
      <form onSubmit={submit} className="space-y-5 text-sm">
        {own ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Name in English">
              <Input className="h-11" maxLength={80} value={form.name_en} onChange={(e) => set({ name_en: e.target.value })} />
            </Field>
            <Field label="Name in Khmer">
              <Input className="h-11" lang="km" maxLength={80} value={form.name_km} onChange={(e) => set({ name_km: e.target.value })} />
            </Field>
            <Field label="Measurement">
              <Select value={form.metric} disabled={!!rule} onChange={(e) => set({ metric: e.target.value })}>
                {Object.entries(METRICS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {tr(v)}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Zone">
              <Select value={form.zone_id} disabled={!!rule} onChange={(e) => set({ zone_id: e.target.value })}>
                <option value="">{tr("All zones")}</option>
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {pick(z)}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Alert when the value is">
              <Select value={form.operator} onChange={(e) => set({ operator: e.target.value })}>
                {Object.entries(OPERATORS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {tr(v)}
                  </option>
                ))}
              </Select>
            </Field>
            {numberField("threshold", msg("Limit"))}
          </div>
        ) : (
          <div>
            <p className="text-base font-semibold">{pick(rule)}</p>
            {rule?.threshold_from_zone && <p className="text-muted-foreground">{tr("The limit is set in the settings of each zone.")}</p>}
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          {!own && !thresholdFixed && numberField("threshold", msg("Limit"))}
          {rule?.operator !== null && numberField("clear_margin", msg("Margin to clear"), msg("The alert ends when the value is this far inside the limit."), 0, 1000)}
          {numberField("hold_sec", msg("Must last (s)"), undefined, { node_offline: 60, camera_offline: 120 }[rule?.code ?? ""] ?? 0, ["node_offline", "camera_offline"].includes(rule?.code ?? "") ? 3600 : 86400)}
          {numberField("cooldown_sec", msg("Repeat message after (s)"), msg("60 to 86400"), 60, 86400)}
          <Field label="Severity">
            <Select value={form.severity} onChange={(e) => set({ severity: e.target.value as Severity })}>
              {Object.entries(SEVERITIES).map(([k, v]) => (
                <option key={k} value={k}>
                  {tr(v)}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <fieldset>
          <legend className="text-base font-semibold">{tr("Telegram recipients")}</legend>
          <div className="grid gap-x-6 sm:grid-cols-2">
            {Object.entries(ROLE_NAMES).map(([role, label]) => (
              <Check
                key={role}
                label={tr("All with the role {role}", { role: tr(label) })}
                checked={recipients.roles.includes(role)}
                onChange={(on) => set({ recipients: { ...recipients, roles: toggle(recipients.roles, role, on) } })}
              />
            ))}
            <Check label="Telegram groups" checked={recipients.groups} onChange={(groups) => set({ recipients: { ...recipients, groups } })} />
            {users.map((u) => (
              <Check
                key={u.id}
                label={u.display_name || u.username}
                checked={recipients.user_ids.includes(u.id)}
                onChange={(on) => set({ recipients: { ...recipients, user_ids: toggle(recipients.user_ids, u.id, on) } })}
              />
            ))}
          </div>
        </fieldset>
        <Check label="Rule is on" checked={form.is_enabled} onChange={(is_enabled) => set({ is_enabled })} />
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy || (own && !(form.name_en.trim() || form.name_km.trim()))}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
