"use client";

import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Field, useAction } from "@/components/common";
import { Button, Input } from "@/components/ui";
import { api, type Session, startSession } from "@/lib/api";

export function PasswordForm() {
  const { tr } = useAuth();
  const { busy, run } = useAction();
  const [now, setNow] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const different = again.length > 0 && next !== again;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const ok = await run(
      async () => startSession(await api<Session>("/auth/change-password", "POST", { current_password: now, new_password: next })),
      tr("Password changed. Other devices were signed out.")
    );
    if (ok) [setNow, setNext, setAgain].forEach((set) => set(""));
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="Current password">
        <Input className="h-11" type="password" autoComplete="current-password" value={now} onChange={(e) => setNow(e.target.value)} required />
      </Field>
      <Field label="New password" hint="12 characters or more. Common passwords are refused.">
        <Input className="h-11" type="password" autoComplete="new-password" minLength={12} maxLength={128} value={next} onChange={(e) => setNext(e.target.value)} required />
      </Field>
      <Field label="New password again" error={different ? tr("The two passwords are different.") : undefined}>
        <Input className="h-11" type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} required />
      </Field>
      <Button type="submit" size="lg" disabled={busy || !next || next !== again}>
        {tr("Change password")}
      </Button>
    </form>
  );
}
