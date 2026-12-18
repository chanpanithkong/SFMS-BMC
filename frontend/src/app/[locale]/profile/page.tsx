"use client";

import { KeyRound, Send, User as UserIcon } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { useLive } from "@/components/live";
import { Badge, Button, Input, PageHeader, Section } from "@/components/ui";
import { api, type Session, startSession } from "@/lib/api";
import { ROLE_NAMES } from "@/lib/labels";

interface TelegramCode {
  code: string;
  bot_name: string | null;
  expires_at: string;
}

export default function ProfilePage() {
  const { user, lang, setLang, tr, errorText } = useAuth();
  const { notify } = useLive();

  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [pwBusy, setPwBusy] = useState(false);

  const [linked, setLinked] = useState(user?.telegram_linked ?? false);
  const [tgCode, setTgCode] = useState<TelegramCode | null>(null);
  const [tgBusy, setTgBusy] = useState(false);

  if (!user) return null;

  const savePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPw !== confirmPw) {
      notify(tr("The new passwords do not match."), false);
      return;
    }
    setPwBusy(true);
    try {
      const session = await api<Session>("/auth/change-password", "POST", { current_password: curPw, new_password: newPw });
      startSession(session);
      setCurPw("");
      setNewPw("");
      setConfirmPw("");
      notify(tr("Password updated."));
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setPwBusy(false);
    }
  };

  const generateTelegram = async () => {
    setTgBusy(true);
    try {
      const res = await api<TelegramCode>("/me/telegram-link", "POST");
      setTgCode(res);
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setTgBusy(false);
    }
  };

  const unlinkTelegram = async () => {
    setTgBusy(true);
    try {
      await api("/me/telegram-link", "DELETE");
      setLinked(false);
      setTgCode(null);
      notify(tr("Telegram unlinked."));
    } catch (err) {
      notify(errorText(err), false);
    } finally {
      setTgBusy(false);
    }
  };

  return (
    <>
      <PageHeader title={tr("My profile")} icon={UserIcon} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Account">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted-foreground">{tr("Username")}</dt>
              <dd className="font-medium">{user.username}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted-foreground">{tr("Role")}</dt>
              <dd>
                <Badge tone="blue">{tr(ROLE_NAMES[user.role] ?? user.role)}</Badge>
              </dd>
            </div>
            <div className="flex items-center justify-between pt-1">
              <dt className="text-muted-foreground">{tr("Language")}</dt>
              <dd className="flex gap-2">
                <Button variant={lang === "en" ? "primary" : "outline"} size="sm" onClick={() => setLang("en")}>
                  {"English"}
                </Button>
                <Button variant={lang === "km" ? "primary" : "outline"} size="sm" onClick={() => setLang("km")}>
                  {"ខ្មែរ"}
                </Button>
              </dd>
            </div>
          </dl>
        </Section>

        <Section title="Telegram alerts">
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-muted-foreground">{tr("Status")}</span>
              <Badge tone={linked ? "emerald" : "neutral"}>{linked ? tr("Linked") : tr("Not linked")}</Badge>
            </div>
            {tgCode && (
              <div className="rounded-lg border border-border bg-muted p-3 text-xs">
                <p className="text-muted-foreground">{tr("Send this code to the Telegram bot within 10 minutes:")}</p>
                <p className="mt-1 font-mono text-base font-semibold tracking-wider text-foreground">{`/link ${tgCode.code}`}</p>
                {tgCode.bot_name && <p className="mt-1 text-muted-foreground">@{tgCode.bot_name}</p>}
              </div>
            )}
            <div className="flex gap-2">
              {linked ? (
                <Button variant="outline" disabled={tgBusy} onClick={() => void unlinkTelegram()}>
                  {tr("Unlink Telegram")}
                </Button>
              ) : (
                <Button disabled={tgBusy} onClick={() => void generateTelegram()}>
                  <Send className="size-4" />
                  {tr("Link Telegram")}
                </Button>
              )}
            </div>
          </div>
        </Section>

        <Section title="Change password" className="lg:col-span-2">
          <form onSubmit={savePassword} className="grid max-w-xl gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="p-cur" className="mb-1 block text-xs font-medium text-muted-foreground">
                {tr("Current password")}
              </label>
              <Input id="p-cur" type="password" required value={curPw} onChange={(e) => setCurPw(e.target.value)} />
            </div>
            <div>
              <label htmlFor="p-new" className="mb-1 block text-xs font-medium text-muted-foreground">
                {tr("New password")}
              </label>
              <Input id="p-new" type="password" required minLength={12} value={newPw} onChange={(e) => setNewPw(e.target.value)} />
            </div>
            <div>
              <label htmlFor="p-confirm" className="mb-1 block text-xs font-medium text-muted-foreground">
                {tr("Repeat new password")}
              </label>
              <Input id="p-confirm" type="password" required minLength={12} value={confirmPw} onChange={(e) => setConfirmPw(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" disabled={pwBusy}>
                <KeyRound className="size-4" />
                {tr("Save password")}
              </Button>
            </div>
          </form>
        </Section>
      </div>
    </>
  );
}
