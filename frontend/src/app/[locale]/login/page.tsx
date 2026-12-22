"use client";

import { CircleAlert, Eye, EyeOff, Leaf, Loader2, LockKeyhole } from "lucide-react";
import React, { useState } from "react";
import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Logo } from "@/components/kit";
import { Button, Input } from "@/components/ui";
import { ApiError, login } from "@/lib/api";

export default function LoginPage() {
  const { tr, errorText } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [shown, setShown] = useState(false);
  const [otp, setOtp] = useState("");
  const [needOtp, setNeedOtp] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(username.trim(), password, needOtp ? otp.trim() : undefined);
    } catch (err) {
      // Two-factor sign-in: the password was right, now the code (FR-AUTH-10)
      if (err instanceof ApiError && err.code === "otp_required" && !needOtp) setNeedOtp(true);
      else setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-hero-tall p-4 sm:p-8">
      <Leaf aria-hidden className="pointer-events-none absolute -right-28 -bottom-36 size-[36rem] fill-white/[0.03] text-white/[0.07]" strokeWidth={0.4} />
      <div className="relative flex justify-end">
        <LanguageSwitch />
      </div>
      <div className="relative m-auto w-full max-w-md py-6">
        <div className="mb-7 flex flex-col items-center gap-3 text-center text-white">
          <Logo className="size-20 rounded-2xl" />
          <h1 className="text-2xl font-bold">{tr("Smart Home and Farm")}</h1>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-2xl bg-card p-6 shadow-card sm:p-8">
          {error && (
            <p role="alert" className="flex gap-2.5 rounded-lg bg-danger-soft px-3.5 py-3 text-sm font-medium text-danger">
              <CircleAlert className="mt-px size-5 shrink-0" aria-hidden />
              {error}
            </p>
          )}
          <div>
            <label htmlFor="username" className="mb-1.5 block text-sm font-medium">
              {tr("Username")}
            </label>
            <Input id="username" autoComplete="username" autoCapitalize="none" required value={username} onChange={(e) => setUsername(e.target.value)} />
          </div>
          <div>
            <label htmlFor="password" className="mb-1.5 block text-sm font-medium">
              {tr("Password")}
            </label>
            <div className="relative">
              <Input id="password" type={shown ? "text" : "password"} className="pr-12" autoComplete="current-password" autoCapitalize="none" required value={password} onChange={(e) => setPassword(e.target.value)} />
              <button type="button" aria-label={shown ? tr("Hide password") : tr("Show password")} onClick={() => setShown(!shown)} className="absolute inset-y-0 right-0 grid w-11 cursor-pointer place-items-center rounded-lg text-muted-foreground hover:text-foreground">
                {shown ? <EyeOff className="size-5" /> : <Eye className="size-5" />}
              </button>
            </div>
          </div>
          {needOtp && (
            <div>
              <label htmlFor="otp" className="mb-1.5 block text-sm font-medium">
                {tr("6-digit code")}
              </label>
              <Input id="otp" className="text-center font-mono text-xl tracking-widest" inputMode="numeric" autoComplete="one-time-code" autoFocus required value={otp} onChange={(e) => setOtp(e.target.value)} />
            </div>
          )}
          <Button type="submit" size="lg" className="w-full text-base font-semibold" disabled={busy}>
            {busy ? <Loader2 className="size-5 animate-spin" /> : <LockKeyhole className="size-5" />}
            {busy ? tr("Signing in...") : tr("Sign in")}
          </Button>
        </form>
      </div>
    </div>
  );
}
