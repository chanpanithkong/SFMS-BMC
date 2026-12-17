"use client";

import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { PasswordForm } from "@/components/password-form";
import { Button, Card } from "@/components/ui";

export default function ChangePasswordPage() {
  const { tr, logout } = useAuth();
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background p-4">
      <LanguageSwitch />
      <Card className="w-full max-w-md p-6">
        <h1 className="text-xl font-semibold">{tr("Choose your own password")}</h1>
        <p className="mt-1 mb-5 text-sm text-muted-foreground">{tr("Your password was set by someone else. Change it before you continue.")}</p>
        <PasswordForm />
        <Button variant="ghost" size="lg" className="mt-3 w-full" onClick={() => void logout()}>
          {tr("Sign out")}
        </Button>
      </Card>
    </main>
  );
}
