"use client";

import { Eye, Sprout } from "lucide-react";
import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Badge, Button, Card, Input, cn } from "@/components/ui";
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
      <div className="mb-6 flex items-center gap-2">
        <div className="inline-flex rounded-lg border border-border bg-muted p-0.5" role="group" aria-label={tr("Language")}>
          <button
            type="button"
            onClick={() => setLang("en")}
            className={cn(
              "min-h-9 rounded-md px-3 text-xs font-medium",
              lang === "en" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
            )}
          >
            {"English"}
          </button>
          <button
            type="button"
            onClick={() => setLang("km")}
            className={cn(
              "min-h-9 rounded-md px-3 text-xs font-medium",
              lang === "km" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
            )}
          >
            {"ខ្មែរ"}
          </button>
        </div>
      </div>

      <Card className="w-full max-w-sm p-6">
        <div className="mb-5 text-center">
          <div className="mx-auto mb-3 flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground">
            <Sprout className="size-6" aria-hidden />
          </div>
          <h1 className="text-lg font-semibold">{tr("Smart Home and Farm")}</h1>
          <div className="mt-2 flex justify-center">
            <Badge tone="blue">
              <Eye className="size-3.5" aria-hidden />
              {tr("Read-only view")}
            </Badge>
          </div>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label htmlFor="username" className="mb-1.5 block text-sm font-medium">
              {tr("Username")}
            </label>
            <Input
              id="username"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="password" className="mb-1.5 block text-sm font-medium">
              {tr("Password")}
            </label>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {needOtp && (
            <div>
              <label htmlFor="otp" className="mb-1.5 block text-sm font-medium">
                {tr("6-digit code")}
              </label>
              <Input
                id="otp"
                inputMode="numeric"
                autoComplete="one-time-code"
                required
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
              />
            </div>
          )}
          {error && (
            <p role="alert" className="rounded-lg border border-danger/30 bg-danger-soft px-3 py-2 text-xs text-danger">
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
