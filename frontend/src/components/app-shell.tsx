"use client";

import { Bell, CalendarClock, Droplets, Egg, House, LayoutDashboard, LogOut, RefreshCw, Sprout, WifiOff } from "lucide-react";
import React, { useEffect } from "react";
import { useAuth } from "@/components/auth-provider";
import { DisplayControls } from "@/components/display-controls";
import { FullscreenButton } from "@/components/fullscreen-button";
import { Logo } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Button, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link, usePathname, useRouter } from "@/i18n/routing";
import type { Alert, Paged } from "@/lib/types";

const NAV_ITEMS = [
  { href: "/", label: msg("Overview"), icon: LayoutDashboard },
  { href: "/house", label: msg("House"), icon: House },
  { href: "/poultry", label: msg("Poultry"), icon: Egg },
  { href: "/hydroponics", label: msg("Hydroponics"), icon: Sprout },
  { href: "/irrigation", label: msg("Irrigation"), icon: Droplets },
  { href: "/schedules", label: msg("Schedules"), icon: CalendarClock },
  { href: "/alerts", label: msg("Alerts"), icon: Bell },
] as const;

/** Round buttons on the coloured top bar. */
export const BAR_BUTTON = "min-h-[42px] min-w-[42px] cursor-pointer items-center justify-center rounded-lg bg-white/[0.12] px-2 sm:min-h-11 sm:min-w-11 sm:px-2.5 text-white ring-1 ring-white/10 transition-colors hover:bg-white/20 focus-visible:outline-white";

/** English or Khmer, on a coloured background. */
export function LanguageSwitch() {
  const { lang, setLang, tr } = useAuth();
  return (
    <div role="group" aria-label={tr("Language")} className="inline-flex items-center rounded-lg bg-white/[0.12] p-1 ring-1 ring-white/10">
      {(["en", "km"] as const).map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          className={cn("min-h-[34px] cursor-pointer rounded-md px-2.5 text-[13px] font-semibold sm:min-h-9 sm:text-xs transition-colors focus-visible:outline-white", lang === l ? "bg-white text-accent-foreground shadow-sm" : "text-white hover:bg-white/10")}
        >
          {l === "en" ? "EN" : "ខ្មែរ"}
        </button>
      ))}
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, status, retry, logout, tr } = useAuth();
  const { connected } = useLive();
  const pathname = usePathname();
  const router = useRouter();

  const isAuthPage = pathname === "/login" || pathname === "/change-password";
  const showShell = status === "ready" && !!user && !user.must_change_password && !isAuthPage;

  const activeAlerts = useApi<Paged<Alert>>(showShell ? "/alerts?active=true&page_size=1" : null, ["alert."]);
  const alertCount = activeAlerts.data?.total ?? 0;

  useEffect(() => {
    if (status !== "ready") return;
    if (!user && pathname !== "/login") {
      router.replace("/login");
    } else if (user?.must_change_password && pathname !== "/change-password") {
      router.replace("/change-password");
    } else if (user && !user.must_change_password && isAuthPage) {
      router.replace("/");
    }
  }, [status, user, pathname, isAuthPage, router]);

  if (status === "loading") {
    return (
      <div role="status" className="grid min-h-screen place-items-center bg-hero-tall p-6 text-white">
        <div className="flex flex-col items-center gap-5">
          <Logo className="size-20 animate-pulse rounded-2xl" />
          <span className="text-sm">{tr("Loading...")}</span>
        </div>
      </div>
    );
  }

  if (status === "unreachable" && !isAuthPage) {
    return (
      <div className="grid min-h-screen place-items-center bg-background p-6">
        <div className="max-w-sm rounded-2xl bg-card p-8 text-center shadow-card">
          <span aria-hidden className="mx-auto grid size-16 place-items-center rounded-full bg-danger-soft text-danger">
            <WifiOff className="size-7" />
          </span>
          <h1 className="mt-4 text-lg font-bold">{tr("No connection to the server.")}</h1>
          <Button className="mt-5" onClick={retry}>
            <RefreshCw className="size-4" />
            {tr("Try again")}
          </Button>
        </div>
      </div>
    );
  }

  if (isAuthPage || !user) {
    return <main className="min-h-screen bg-background">{children}</main>;
  }

  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`));

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="z-30 bg-background/90 px-3 pt-3 pb-1 backdrop-blur-md sm:px-6 lg:sticky lg:top-0">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-x-4 gap-y-2.5 rounded-2xl bg-hero p-2.5 text-white shadow-card min-[1700px]:flex-nowrap">
          <Link href="/" aria-label={tr("Smart Home and Farm")} className="flex min-w-0 items-center gap-3 rounded-lg focus-visible:outline-white">
            <span className="relative shrink-0">
              <Logo className="size-[42px] sm:size-11" />
              <span aria-hidden className={cn("absolute -top-1 -right-1 size-3.5 rounded-full border-2 border-white", connected ? "bg-success" : "bg-destructive")} />
            </span>
            <span className="hidden min-w-0 leading-tight sm:block">
              <span className="block text-base font-bold">SHF</span>
              <span className="block truncate text-xs text-white/85">{tr("Smart Home and Farm")}</span>
            </span>
          </Link>

          <nav aria-label={tr("Navigation")} className="no-scrollbar order-last hidden w-full min-w-0 items-center gap-1 overflow-x-auto rounded-xl bg-black/[0.16] p-1 lg:flex min-[1700px]:order-none min-[1700px]:w-auto">
            {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
              const on = isActive(href);
              return (
                <Link
                  key={href}
                  href={href}
                  aria-current={on ? "page" : undefined}
                  className={cn(
                    "flex min-h-11 flex-1 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg px-3 text-sm font-semibold transition-colors focus-visible:-outline-offset-2 focus-visible:outline-white",
                    on ? "bg-white text-accent-foreground shadow-sm" : "text-white hover:bg-white/10"
                  )}
                >
                  <Icon className="size-4 shrink-0" aria-hidden />
                  {tr(label)}
                  {href === "/alerts" && alertCount > 0 && <span className="shrink-0 rounded-full bg-destructive px-1.5 py-0.5 text-xs font-bold text-white tabular-nums">{alertCount}</span>}
                </Link>
              );
            })}
          </nav>

          <div className="flex shrink-0 items-center gap-2">
            <LanguageSwitch />
            <DisplayControls />
            <FullscreenButton />
            <button type="button" onClick={() => void logout()} aria-label={tr("Sign out")} className={cn("flex", BAR_BUTTON)}>
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
      </header>

      {!connected && (
        <div role="alert" className="mx-3 mt-3 flex items-center justify-center gap-2 rounded-xl bg-danger-soft px-4 py-3 text-sm font-semibold text-danger sm:mx-6">
          <WifiOff className="size-4 shrink-0" aria-hidden />
          <span>{tr("Connection lost. Trying to reconnect...")}</span>
        </div>
      )}

      <main className="mx-auto w-full max-w-[1600px] flex-1 px-3 pt-4 pb-28 sm:px-6 lg:pb-8">{children}</main>

      {/* On a phone: all pages at the bottom, within reach of the thumb. Only the open page shows its name. */}
      <nav aria-label={tr("Navigation")} className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-card/95 px-2 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] backdrop-blur-md lg:hidden">
        <ul className="mx-auto flex max-w-xl items-center justify-between">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const on = isActive(href);
            const count = href === "/alerts" ? alertCount : 0;
            return (
              <li key={href} className={cn("min-w-0", !on && "shrink-0")}>
                <Link
                  href={href}
                  aria-current={on ? "page" : undefined}
                  aria-label={count ? `${tr(label)}: ${count}` : tr(label)}
                  className={cn("relative flex h-11 min-w-[38px] items-center justify-center gap-1.5 rounded-xl text-[13px] font-bold", on ? "bg-primary px-2.5 text-primary-foreground" : "text-muted-foreground")}
                >
                  <Icon className="size-[21px] shrink-0" aria-hidden />
                  {on && <span className="truncate">{tr(label)}</span>}
                  {count > 0 && !on && <span aria-hidden className="absolute top-0.5 right-0 rounded-full bg-destructive px-1.5 text-[11px] leading-4 text-white tabular-nums">{count}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </div>
  );
}
