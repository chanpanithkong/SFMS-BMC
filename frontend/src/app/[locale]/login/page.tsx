"use client";

import { Languages, Sprout } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Button, Card, Input, cn } from "@/components/ui";
import { ApiError, login } from "@/lib/api";

export default function LoginPage() {
  const { lang, setLang, tr, errorText } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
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
      if (err instanceof ApiError && err.code === "totp_required") {
        setNeedOtp(true);
      } else {
        setError(errorText(err));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-4">
      <div className="mb-6">
        <div role="group" aria-label={tr("Language")} className="inline-flex items-center rounded-xl border border-zinc-200 bg-white p-0.5 shadow-sm">
          <span className="pl-2 pr-1 text-zinc-400">
            <Languages className="size-3.5" aria-hidden />
          </span>
          <button
            type="button"
            onClick={() => setLang("en")}
            className={cn(
              "min-h-[34px] rounded-lg px-3 text-xs font-semibold transition-all",
              lang === "en" ? "bg-primary text-primary-foreground" : "text-zinc-600 hover:text-zinc-950"
            )}
          >
            {"EN"}
          </button>
          <button
            type="button"
            onClick={() => setLang("km")}
            className={cn(
              "min-h-[34px] rounded-lg px-3 text-xs font-semibold transition-all",
              lang === "km" ? "bg-primary text-primary-foreground" : "text-zinc-600 hover:text-zinc-950"
            )}
          >
            {"ខ្មែរ"}
          </button>
        </div>
      </div>

      <Card className="w-full max-w-sm p-6">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-sm">
            <Sprout className="size-6" aria-hidden />
          </div>
          <h1 className="text-lg font-bold tracking-tight text-zinc-950">{tr("Smart Home and Farm")}</h1>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label htmlFor="username" className="mb-1.5 block text-xs font-semibold text-zinc-700">
              {tr("Username")}
            </label>
            <Input id="username" autoComplete="username" required value={username} onChange={(e) => setUsername(e.target.value)} />
          </div>
          <div>
            <label htmlFor="password" className="mb-1.5 block text-xs font-semibold text-zinc-700">
              {tr("Password")}
            </label>
            <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          {needOtp && (
            <div>
              <label htmlFor="otp" className="mb-1.5 block text-xs font-semibold text-zinc-700">
                {tr("6-digit code")}
              </label>
              <Input id="otp" inputMode="numeric" autoComplete="one-time-code" required value={otp} onChange={(e) => setOtp(e.target.value)} />
            </div>
          )}
          {error && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {error}
            </p>
          )}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>
            {busy ? tr("Signing in...") : tr("Sign in")}
          </Button>
        </form>
      </Card>
    </div>
  );
}
