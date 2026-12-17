"use client";

import { KeyRound, LogOut, Pencil, Plus, Users } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Check, Confirm, Field, FormButtons, Load, useAction } from "@/components/common";
import { useApi, useLive } from "@/components/live";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui";
import { api, type User } from "@/lib/api";
import { ROLE_NAMES } from "@/lib/labels";

type Account = User & { is_active: boolean };

export default function UsersPage() {
  const { tr, user: me } = useAuth();
  const { connected } = useLive();
  const { busy, run } = useAction();
  const users = useApi<Account[]>("/admin/users");
  const [editing, setEditing] = useState<Account | "new" | null>(null);
  const [password, setPassword] = useState<Account | null>(null);
  const [ending, setEnding] = useState<Account | null>(null);
  return (
    <>
      <PageHeader
        title="Users"
        subtitle="Admins manage everything, users operate the pumps and alerts, viewers only look."
        icon={Users}
        action={
          <Button size="lg" onClick={() => setEditing("new")} disabled={!connected}>
            <Plus className="size-4" />
            {tr("Add user")}
          </Button>
        }
      />
      <Card>
        <Load of={users}>
          {(all) => (
            <ul className="divide-y divide-border">
              {all.map((u) => (
                <li key={u.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
                  <div className="min-w-0 flex-1 basis-56 space-y-1 text-sm">
                    <p className="break-words font-semibold">
                      {u.display_name || u.username}
                      {u.id === me?.id && ` (${tr("you")})`}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-muted-foreground">@{u.username}</span>
                      <Badge tone={u.role === "admin" ? "indigo" : "slate"}>{tr(ROLE_NAMES[u.role])}</Badge>
                      {!u.is_active && <Badge tone="rose">{tr("Disabled")}</Badge>}
                      {u.must_change_password && <Badge tone="amber">{tr("Must change password")}</Badge>}
                      {u.telegram_linked && <Badge tone="blue">Telegram</Badge>}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="lg" disabled={!connected} onClick={() => setEditing(u)}>
                      <Pencil className="size-4" />
                      {tr("Edit")}
                    </Button>
                    {u.id !== me?.id && (
                      <>
                        <Button variant="outline" size="lg" disabled={!connected} onClick={() => setPassword(u)}>
                          <KeyRound className="size-4" />
                          {tr("Set password")}
                        </Button>
                        <Button variant="outline" size="lg" disabled={!connected} onClick={() => setEnding(u)}>
                          <LogOut className="size-4" />
                          {tr("Sign out everywhere")}
                        </Button>
                      </>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Load>
      </Card>
      {editing && <UserDialog account={editing === "new" ? null : editing} onClose={() => setEditing(null)} onDone={users.reload} />}
      {password && <PasswordDialog account={password} onClose={() => setPassword(null)} onDone={users.reload} />}
      <Confirm
        open={ending !== null}
        title="Sign out everywhere"
        action="Sign out"
        busy={busy}
        onClose={() => setEnding(null)}
        onConfirm={async () => {
          await run(() => api(`/admin/users/${ending?.id}/revoke-sessions`, "POST"), tr("All sessions were ended."));
          setEnding(null);
        }}
      >
        <p>{tr("End all sessions of {name}? The person can sign in again.", { name: ending?.display_name || ending?.username || "" })}</p>
      </Confirm>
    </>
  );
}

function UserDialog({ account, onClose, onDone }: { account: Account | null; onClose: () => void; onDone: () => void }) {
  const { tr } = useAuth();
  const { busy, run } = useAction();
  const [form, setForm] = useState({
    username: account?.username ?? "",
    display_name: account?.display_name ?? "",
    role: account?.role ?? "user",
    preferred_lang: account?.preferred_lang ?? "km",
    is_active: account?.is_active ?? true,
    password: "",
  });
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const { username, password, is_active, ...common } = form;
    const ok = await run(
      () => (account ? api(`/admin/users/${account.id}`, "PATCH", { ...common, is_active }) : api("/admin/users", "POST", { ...common, username, password })),
      tr("Saved.")
    );
    if (ok) {
      onDone();
      onClose();
    }
  };
  return (
    <Modal open onClose={onClose} title={account ? "Edit user" : "Add user"} maxWidth="max-w-md">
      <form onSubmit={submit} className="space-y-4">
        {!account && (
          <Field label="Username" hint="Small letters, digits, dots and hyphens.">
            <Input className="h-11" autoComplete="off" autoCapitalize="none" required pattern="[a-z0-9][a-z0-9._\-]{2,49}" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
          </Field>
        )}
        <Field label="Name">
          <Input className="h-11" maxLength={120} value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
        </Field>
        <Field label="Role">
          <Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as User["role"] })}>
            {Object.entries(ROLE_NAMES).map(([k, v]) => (
              <option key={k} value={k}>
                {tr(v)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Language">
          <Select value={form.preferred_lang} onChange={(e) => setForm({ ...form, preferred_lang: e.target.value as User["preferred_lang"] })}>
            <option value="en">{"English"}</option>
            <option value="km">{"ខ្មែរ"}</option>
          </Select>
        </Field>
        {account ? (
          <Check label="Account is active" checked={form.is_active} onChange={(is_active) => setForm({ ...form, is_active })} />
        ) : (
          <Field label="First password" hint="12 characters or more. The person must change it at the first sign-in.">
            <Input className="h-11" type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </Field>
        )}
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}

function PasswordDialog({ account, onClose, onDone }: { account: Account; onClose: () => void; onDone: () => void }) {
  const { tr } = useAuth();
  const { busy, run } = useAction();
  const [password, setPassword] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await run(() => api(`/admin/users/${account.id}/reset-password`, "POST", { password }), tr("Saved."))) {
      onDone();
      onClose();
    }
  };
  return (
    <Modal open onClose={onClose} title="Set password" maxWidth="max-w-md">
      <form onSubmit={submit} className="space-y-4 text-sm">
        <p>{tr("{name} is signed out and must change this password at the next sign-in.", { name: account.display_name || account.username })}</p>
        <Field label="New password" hint="12 characters or more. Common passwords are refused.">
          <Input className="h-11" type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <FormButtons>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            {tr("Cancel")}
          </Button>
          <Button type="submit" size="lg" disabled={busy}>
            {tr("Save")}
          </Button>
        </FormButtons>
      </form>
    </Modal>
  );
}
