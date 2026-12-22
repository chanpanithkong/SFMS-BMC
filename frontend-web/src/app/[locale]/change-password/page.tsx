"use client";

import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Logo } from "@/components/kit";
import { PasswordForm } from "@/components/password-form";
import { Button, Card } from "@/components/ui";

export default function ChangePasswordPage() {
  const { tr, logout } = useAuth();
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-hero-tall p-4">
      <Logo className="size-16 rounded-2xl" />
      <LanguageSwitch />
      <Card className="w-full max-w-md rounded-2xl p-6 sm:p-8">
        <h1 className="text-2xl font-bold">{tr("Choose your own password")}</h1>
        <p className="mt-1 mb-5 text-sm text-muted-foreground">{tr("Your password was set by someone else. Change it before you continue.")}</p>
        <PasswordForm />
        <Button variant="ghost" size="lg" className="mt-3 w-full" onClick={() => void logout()}>
          {tr("Sign out")}
        </Button>
      </Card>
    </main>
  );
}
