"use client";

import { BellRing, Languages, Loader2, LockKeyhole, ShieldCheck, Sprout, WifiOff } from "lucide-react";
import React, { useState } from "react";
import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Field } from "@/components/common";
import { Button, Input } from "@/components/ui";
import { msg } from "@/i18n/key";
import { ApiError, login } from "@/lib/api";

const FEATURES = [
  { icon: Sprout, title: msg("Live hydroponics"), text: msg("pH, EC, temperature, tank level and pump state of every reservoir.") },
  { icon: BellRing, title: msg("Alerts in the app and on Telegram"), text: msg("Low water, stopped circulation, power cuts and wrong nutrient values.") },
  { icon: ShieldCheck, title: msg("Protected dosing"), text: msg("Short pulses, mixing time and daily limits are kept by the device itself.") },
  { icon: WifiOff, title: msg("Works without Internet"), text: msg("The pumps keep their programme when the network or the server stops.") },
  { icon: Languages, title: msg("English and Khmer"), text: msg("Every screen, message and alert is available in both languages.") },
];

export default function LoginPage() {
  const { tr, errorText } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [askOtp, setAskOtp] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(username.trim(), password, askOtp ? otp : undefined); // the shell then opens the requested page
    } catch (err) {
      // An admin with two-factor sign-in: the password was right, now the code (FR-AUTH-10)
      if (err instanceof ApiError && err.code === "otp_required" && !askOtp) setAskOtp(true);
      else setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-[linear-gradient(150deg,oklch(0.3_0.06_175),oklch(0.22_0.045_195))] p-12 text-white lg:flex lg:flex-col">
        <div aria-hidden className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(255_255_255/0.06)_1px,transparent_0)] [background-size:22px_22px]" />
        <div className="relative flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-white/10 ring-1 ring-white/20">
            <Sprout className="size-5" />
          </span>
          <div>
            <p className="font-semibold">SHF</p>
            <p className="text-xs text-white/75">{tr("Smart Home and Farm")}</p>
          </div>
        </div>
        <div className="relative my-auto max-w-lg">
          <h2 className="text-3xl leading-tight font-semibold">{tr("See and control your farm from one place.")}</h2>
          <ul className="mt-8 grid gap-5">
            {FEATURES.map((f) => (
              <li key={f.title} className="flex gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <f.icon className="size-4" />
                </span>
                <span>
                  <span className="block text-sm font-medium">{tr(f.title)}</span>
                  <span className="block text-sm text-white/75">{tr(f.text)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>
      <main className="flex flex-col p-6 sm:p-12">
        <div className="flex justify-end">
          <LanguageSwitch />
        </div>
        <div className="m-auto w-full max-w-sm py-8">
          <p className="mb-6 text-sm text-muted-foreground lg:hidden">{tr("Smart Home and Farm")}</p>
          <h1 className="text-2xl font-semibold">{tr("Sign in")}</h1>
          <p className="mt-1 mb-7 text-sm text-muted-foreground">{tr("Forgot your password? Ask an admin to set a new one.")}</p>
          <form onSubmit={submit} className="space-y-4">
            {error && (
              <div role="alert" className="rounded-lg border border-danger/20 bg-danger-soft px-3.5 py-2.5 text-sm text-danger">
                {error}
              </div>
            )}
            <Field label="Username">
              <Input className="h-11" autoComplete="username" autoCapitalize="none" value={username} onChange={(e) => setUsername(e.target.value)} required />
            </Field>
            <Field label="Password">
              <Input className="h-11" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </Field>
            {askOtp && (
              <Field label="Code from your authenticator app" hint="6 digits. A new code appears every 30 seconds.">
                <Input
                  className="h-11 font-mono tracking-widest"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                  autoFocus
                  required
                />
              </Field>
            )}
            <Button type="submit" size="lg" className="w-full" disabled={busy}>
              {busy ? <Loader2 className="size-4 animate-spin" /> : <LockKeyhole className="size-4" />}
              {tr("Sign in")}
            </Button>
          </form>
        </div>
      </main>
    </div>
  );
}
