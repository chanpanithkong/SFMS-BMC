"use client";

import { KeyRound, MessageCircle, Moon, Send, ShieldCheck, UserCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Confirm, Field, useAction } from "@/components/common";
import { PasswordForm } from "@/components/password-form";
import { Badge, Button, Input, PageHeader, Section } from "@/components/ui";
import { api, type User } from "@/lib/api";
import { ROLE_NAMES } from "@/lib/labels";

interface Code {
  code: string;
  url: string | null;
}

export default function ProfilePage() {
  const { user, tr } = useAuth();
  const { busy, run } = useAction();
  const [linked, setLinked] = useState(user?.telegram_linked ?? false);
  const [code, setCode] = useState<Code | null>(null);
  const [asking, setAsking] = useState(false);
  const [fbLinked, setFbLinked] = useState(user?.facebook_linked ?? false);
  const [fbCode, setFbCode] = useState<Code | null>(null);
  const [askingFb, setAskingFb] = useState(false);
  const [quiet, setQuiet] = useState(user?.quiet_hours ?? null);
  const [start, setStart] = useState(user?.quiet_hours?.start ?? "22:00");
  const [end, setEnd] = useState(user?.quiet_hours?.end ?? "06:00");
  const [totpOn, setTotpOn] = useState(user?.totp_enabled ?? false);
  const [secret, setSecret] = useState<{ secret: string; uri: string } | null>(null);
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [turningOff, setTurningOff] = useState(false);

  const saveQuiet = (body: { start?: string; end?: string }) =>
    run(async () => setQuiet((await api<User>("/me/quiet-hours", "PATCH", body)).quiet_hours), "Saved");

  useEffect(() => {
    if (!code) return;
    const timer = window.setInterval(async () => {
      const me = await api<{ telegram_linked: boolean }>("/me").catch(() => null);
      if (me?.telegram_linked) {
        setLinked(true);
        setCode(null);
      }
    }, 3000);
    const end = window.setTimeout(() => setCode(null), 600000);
    return () => {
      window.clearInterval(timer);
      window.clearTimeout(end);
    };
  }, [code]);

  useEffect(() => {
    if (!fbCode) return;
    const timer = window.setInterval(async () => {
      const me = await api<{ facebook_linked: boolean }>("/me").catch(() => null);
      if (me?.facebook_linked) {
        setFbLinked(true);
        setFbCode(null);
      }
    }, 3000);
    const end = window.setTimeout(() => setFbCode(null), 600000);
    return () => {
      window.clearInterval(timer);
      window.clearTimeout(end);
    };
  }, [fbCode]);

  if (!user) return null;
  return (
    <>
      <PageHeader title="My profile" icon={UserCheck} />
      <div className="gap-5 lg:columns-2 [&>*]:mb-5 [&>*]:break-inside-avoid">
        <Section title="Account" icon={UserCheck}>
          <div className="flex items-center gap-4">
            <span aria-hidden className="grid size-16 shrink-0 place-items-center rounded-2xl bg-hero text-2xl font-bold text-white">
              {[...(user.display_name || user.username)].slice(0, 1).join("").toUpperCase()}
            </span>
            <div className="min-w-0">
              <p className="break-words text-lg font-bold">{user.display_name || user.username}</p>
              <p className="break-words text-sm text-muted-foreground">@{user.username}</p>
              <Badge tone="indigo" className="mt-1.5">
                {tr(ROLE_NAMES[user.role])}
              </Badge>
            </div>
          </div>
          <div className="mt-5 space-y-2">
            <p className="text-sm font-medium">{tr("Language")}</p>
            <LanguageSwitch className="inline-flex" />
            <p className="text-xs text-muted-foreground">{tr("Also used for your Telegram messages.")}</p>
          </div>
        </Section>
        <Section title="Telegram alerts" icon={Send} description="Link your Telegram account to receive alerts on your phone.">
          <div className="space-y-4 text-sm">
            <Badge tone={linked ? "emerald" : "slate"}>{linked ? tr("Linked") : tr("Not linked")}</Badge>
            {linked ? (
              <div>
                <Button variant="outline" size="lg" onClick={() => setAsking(true)}>
                  {tr("Remove link")}
                </Button>
              </div>
            ) : code ? (
              <div className="space-y-3">
                <p>{tr("Send this message to the bot within 10 minutes. The code works once.")}</p>
                <p className="w-fit rounded-lg border border-border bg-muted/50 px-3 py-2 font-mono select-all">{`/start ${code.code}`}</p>
                {code.url && (
                  <a href={code.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-4 font-medium text-primary-foreground">
                    <Send className="size-4" />
                    {tr("Open Telegram")}
                  </a>
                )}
              </div>
            ) : (
              <div>
                <Button size="lg" disabled={busy} onClick={() => void run(async () => setCode(await api<Code>("/me/telegram-link", "POST")))}>
                  <Send className="size-4" />
                  {tr("Link Telegram")}
                </Button>
              </div>
            )}
          </div>
        </Section>
        <Section title="Facebook Messenger alerts" icon={MessageCircle} description="Link your Facebook Messenger account to receive alerts on your phone.">
          <div className="space-y-4 text-sm">
            <Badge tone={fbLinked ? "emerald" : "slate"}>{fbLinked ? tr("Linked") : tr("Not linked")}</Badge>
            {fbLinked ? (
              <div>
                <Button variant="outline" size="lg" onClick={() => setAskingFb(true)}>
                  {tr("Remove link")}
                </Button>
              </div>
            ) : fbCode ? (
              <div className="space-y-3">
                <p>{tr("Send this code to the Facebook page within 10 minutes. The code works once.")}</p>
                <p className="w-fit rounded-lg border border-border bg-muted/50 px-3 py-2 font-mono select-all">{fbCode.code}</p>
                {fbCode.url && (
                  <a href={fbCode.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-4 font-medium text-primary-foreground">
                    <MessageCircle className="size-4" />
                    {tr("Open Messenger")}
                  </a>
                )}
              </div>
            ) : (
              <div>
                <Button size="lg" disabled={busy} onClick={() => void run(async () => setFbCode(await api<Code>("/me/facebook-link", "POST")))}>
                  <MessageCircle className="size-4" />
                  {tr("Link Facebook Messenger")}
                </Button>
              </div>
            )}
          </div>
        </Section>
        <Section title="Quiet hours" icon={Moon} description="During quiet hours, only critical alerts reach your Telegram. The others arrive in one message afterwards.">
          <div className="space-y-4 text-sm">
            <Badge tone={quiet ? "emerald" : "slate"}>
              <Moon className="size-3.5" />
              {quiet ? tr("On, {start} to {end}", { start: quiet.start, end: quiet.end }) : tr("Off")}
            </Badge>
            <div className="grid grid-cols-2 gap-3 sm:max-w-xs">
              <Field label="From">
                <Input className="h-11" type="time" value={start} onChange={(e) => setStart(e.target.value)} />
              </Field>
              <Field label="Until">
                <Input className="h-11" type="time" value={end} onChange={(e) => setEnd(e.target.value)} />
              </Field>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="lg" disabled={busy || !start || !end || start === end} onClick={() => void saveQuiet({ start, end })}>
                {tr("Save quiet hours")}
              </Button>
              {quiet && (
                <Button variant="outline" size="lg" disabled={busy} onClick={() => void saveQuiet({})}>
                  {tr("Turn off")}
                </Button>
              )}
            </div>
          </div>
        </Section>
        {user.role === "admin" && (
          <Section title="Two-factor sign-in" icon={ShieldCheck} description="Sign-in then also asks for a code from an authenticator app on your phone.">
            <div className="space-y-4 text-sm">
              <Badge tone={totpOn ? "emerald" : "slate"}>{totpOn ? tr("On") : tr("Off")}</Badge>
              {totpOn ? (
                <div>
                  <Button variant="outline" size="lg" onClick={() => setTurningOff(true)}>
                    {tr("Turn off")}
                  </Button>
                </div>
              ) : secret ? (
                <form
                  className="space-y-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (await run(() => api("/me/totp/enable", "POST", { code: otp }), "Two-factor sign-in is on.")) {
                      setTotpOn(true);
                      setSecret(null);
                      setOtp("");
                    }
                  }}
                >
                  <p>{tr("Add this key to an authenticator app, such as Google Authenticator or Aegis, as a time-based key. Then enter the code it shows. The key is valid for 10 minutes.")}</p>
                  <p className="w-fit rounded-lg border border-border bg-muted/50 px-3 py-2 font-mono break-all select-all">{secret.secret}</p>
                  <a href={secret.uri} className="inline-flex min-h-11 items-center text-primary underline">
                    {tr("Open in the authenticator app on this phone")}
                  </a>
                  <Field label="Code from your authenticator app">
                    <Input className="h-11 font-mono tracking-widest sm:max-w-40" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} required />
                  </Field>
                  <Button type="submit" size="lg" disabled={busy || otp.length !== 6}>
                    {tr("Turn on")}
                  </Button>
                </form>
              ) : (
                <div className="space-y-2">
                  <Button size="lg" disabled={busy} onClick={() => void run(async () => setSecret(await api("/me/totp/setup", "POST")))}>
                    <KeyRound className="size-4" />
                    {tr("Set up")}
                  </Button>
                  <p className="text-xs text-muted-foreground">{tr("If you lose the phone, another admin sets a new password for you, which also turns this off.")}</p>
                </div>
              )}
            </div>
          </Section>
        )}
        <Section title="Password" icon={KeyRound} description="Changing it signs out all your other devices.">
          <PasswordForm />
        </Section>
      </div>
      <Confirm
        open={turningOff}
        title="Turn off two-factor sign-in"
        action="Turn off"
        danger
        busy={busy}
        onClose={() => setTurningOff(false)}
        onConfirm={async () => {
          if (await run(() => api("/me/totp/disable", "POST", { password, code: otp }))) {
            setTotpOn(false);
            setTurningOff(false);
          }
          setPassword("");
          setOtp("");
        }}
      >
        <div className="grid gap-3">
          <Field label="Password">
            <Input className="h-11" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Field label="Code from your authenticator app">
            <Input className="h-11 font-mono" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} />
          </Field>
        </div>
      </Confirm>
      <Confirm
        open={asking}
        title="Remove link"
        action="Remove link"
        danger
        busy={busy}
        onClose={() => setAsking(false)}
        onConfirm={async () => {
          if (await run(() => api("/me/telegram-link", "DELETE"))) setLinked(false);
          setAsking(false);
        }}
      >
        <p>{tr("You will no longer receive alerts in your private Telegram chat.")}</p>
      </Confirm>
      <Confirm
        open={askingFb}
        title="Remove link"
        action="Remove link"
        danger
        busy={busy}
        onClose={() => setAskingFb(false)}
        onConfirm={async () => {
          if (await run(() => api("/me/facebook-link", "DELETE"))) setFbLinked(false);
          setAskingFb(false);
        }}
      >
        <p>{tr("You will no longer receive alerts in your Facebook Messenger chat.")}</p>
      </Confirm>
    </>
  );
}
