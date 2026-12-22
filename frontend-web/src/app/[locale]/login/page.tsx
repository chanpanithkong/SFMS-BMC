"use client";

import { BellRing, CircleAlert, Eye, EyeOff, Languages, Leaf, Loader2, LockKeyhole, ShieldCheck, Sprout, WifiOff } from "lucide-react";
import React, { useState } from "react";
import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Field } from "@/components/common";
import { Logo } from "@/components/kit";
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
  const [shown, setShown] = useState(false);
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
    <div className="relative grid min-h-screen overflow-hidden bg-hero-tall lg:grid-cols-[1.15fr_1fr] lg:p-3">
      <Leaf aria-hidden className="pointer-events-none absolute -bottom-40 -left-32 size-[38rem] fill-white/[0.03] text-white/[0.06]" strokeWidth={0.4} />
      <aside className="relative hidden p-12 text-white lg:flex lg:flex-col xl:p-16">
        <div className="relative flex items-center gap-3.5">
          <Logo className="size-12" />
          <div>
            <p className="text-lg font-bold">SHF</p>
            <p className="text-sm text-white/85">{tr("Smart Home and Farm")}</p>
          </div>
        </div>
        <div className="relative my-auto max-w-xl py-10">
          <h2 className="text-4xl leading-tight font-bold tracking-tight xl:text-5xl xl:leading-[1.12]">{tr("See and control your farm from one place.")}</h2>
          <ul className="mt-10 grid gap-5">
            {FEATURES.map((f) => (
              <li key={f.title} className="flex gap-4">
                <span className="grid size-11 shrink-0 place-items-center rounded-lg bg-white/[0.12] text-leaf ring-1 ring-white/10">
                  <f.icon className="size-5" />
                </span>
                <span>
                  <span className="block font-semibold">{tr(f.title)}</span>
                  <span className="block text-sm text-white/80">{tr(f.text)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>
      <main className="relative flex flex-col p-4 sm:p-10 lg:rounded-2xl lg:bg-background">
        <div className="flex justify-end">
          <LanguageSwitch />
        </div>
        <div className="m-auto w-full max-w-md py-8">
          <div className="mb-7 flex flex-col items-center gap-3 text-center text-white lg:hidden">
            <Logo className="size-20 rounded-2xl" />
            <p className="text-2xl font-bold">{tr("Smart Home and Farm")}</p>
          </div>
          <div className="rounded-2xl bg-card p-6 text-card-foreground shadow-card sm:p-8">
            <h1 className="text-2xl font-bold tracking-tight">{tr("Sign in")}</h1>
            <p className="mt-1 mb-6 text-sm text-muted-foreground">{tr("Forgot your password? Ask an admin to set a new one.")}</p>
            <form onSubmit={submit} className="space-y-4">
              {error && (
                <div role="alert" className="flex gap-2.5 rounded-lg bg-danger-soft px-3.5 py-3 text-sm font-medium text-danger">
                  <CircleAlert className="mt-px size-5 shrink-0" />
                  {error}
                </div>
              )}
              <Field label="Username">
                <Input className="h-12" autoComplete="username" autoCapitalize="none" value={username} onChange={(e) => setUsername(e.target.value)} required />
              </Field>
              <div className="relative">
                <Field label="Password">
                  <Input className="h-12 pr-12" type={shown ? "text" : "password"} autoComplete="current-password" autoCapitalize="none" value={password} onChange={(e) => setPassword(e.target.value)} required />
                </Field>
                <button
                  type="button"
                  aria-label={shown ? tr("Hide password") : tr("Show password")}
                  onClick={() => setShown(!shown)}
                  className="absolute right-0.5 bottom-0.5 grid size-11 cursor-pointer place-items-center rounded-lg text-muted-foreground hover:text-foreground"
                >
                  {shown ? <EyeOff className="size-5" /> : <Eye className="size-5" />}
                </button>
              </div>
              {askOtp && (
                <Field label="Code from your authenticator app" hint="6 digits. A new code appears every 30 seconds.">
                  <Input
                    className="h-12 text-center font-mono text-xl tracking-widest"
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
              <Button type="submit" size="lg" className="h-12 w-full text-base" disabled={busy}>
                {busy ? <Loader2 className="size-5 animate-spin" /> : <LockKeyhole className="size-5" />}
                {tr("Sign in")}
              </Button>
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}
