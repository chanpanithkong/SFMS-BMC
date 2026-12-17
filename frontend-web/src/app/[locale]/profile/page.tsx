"use client";

import { Send, UserCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { LanguageSwitch } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Confirm, useAction } from "@/components/common";
import { PasswordForm } from "@/components/password-form";
import { Badge, Button, PageHeader, Section } from "@/components/ui";
import { api } from "@/lib/api";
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

  if (!user) return null;
  return (
    <>
      <PageHeader title="My profile" icon={UserCheck} />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section title="Account">
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
            <dt className="text-muted-foreground">{tr("Name")}</dt>
            <dd className="break-words">{user.display_name}</dd>
            <dt className="text-muted-foreground">{tr("Username")}</dt>
            <dd className="break-words">{user.username}</dd>
            <dt className="text-muted-foreground">{tr("Role")}</dt>
            <dd>{tr(ROLE_NAMES[user.role])}</dd>
          </dl>
          <div className="mt-5 space-y-2">
            <p className="text-sm font-medium">{tr("Language")}</p>
            <LanguageSwitch className="inline-flex" />
            <p className="text-xs text-muted-foreground">{tr("Also used for your Telegram messages.")}</p>
          </div>
        </Section>
        <Section title="Telegram alerts" description="Link your Telegram account to receive alerts on your phone.">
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
        <Section title="Password" description="Changing it signs out all your other devices.">
          <PasswordForm />
        </Section>
      </div>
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
    </>
  );
}
