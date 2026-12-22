"use client";

import { KeyRound } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Button, Card, Input } from "@/components/ui";
import { api, type Session, startSession } from "@/lib/api";

export default function ChangePasswordPage() {
  const { tr, errorText, logout } = useAuth();
  const [now, setNow] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (next !== confirm) {
      setError(tr("The new passwords do not match."));
      return;
    }
    setBusy(true);
    setError("");
    try {
      const session = await api<Session>("/auth/change-password", "POST", { current_password: now, new_password: next });
      startSession(session);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-hero-tall p-4">
      <Card className="w-full max-w-sm p-6">
        <div className="mb-4 flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-xl bg-accent text-accent-foreground">
            <KeyRound className="size-5" aria-hidden />
          </div>
          <div>
            <h1 className="text-lg font-bold">{tr("Change password")}</h1>
            <p className="text-xs text-muted-foreground">{tr("Choose a new password of at least 12 characters.")}</p>
          </div>
        </div>
        <form onSubmit={submit} className="space-y-3">
          <div>
            <label htmlFor="cur" className="mb-1 block text-sm font-medium">
              {tr("Current password")}
            </label>
            <Input id="cur" type="password" required value={now} onChange={(e) => setNow(e.target.value)} />
          </div>
          <div>
            <label htmlFor="new" className="mb-1 block text-sm font-medium">
              {tr("New password")}
            </label>
            <Input id="new" type="password" required minLength={12} value={next} onChange={(e) => setNext(e.target.value)} />
          </div>
          <div>
            <label htmlFor="confirm" className="mb-1 block text-sm font-medium">
              {tr("Repeat new password")}
            </label>
            <Input id="confirm" type="password" required minLength={12} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </div>
          {error && (
            <p role="alert" className="rounded-lg border border-danger/30 bg-danger-soft px-3 py-2 text-xs text-danger">
              {error}
            </p>
          )}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>
            {tr("Save password")}
          </Button>
          <Button variant="ghost" className="w-full" onClick={() => void logout()}>
            {tr("Sign out")}
          </Button>
        </form>
      </Card>
    </div>
  );
}
