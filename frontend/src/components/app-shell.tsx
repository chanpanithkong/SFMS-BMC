"use client";

import {
  Bell,
  Bird,
  CalendarClock,
  Droplets,
  Home,
  Languages,
  LayoutDashboard,
  LogOut,
  RefreshCw,
  Sprout,
  WifiOff,
} from "lucide-react";
import React, { useEffect } from "react";
import { useAuth } from "@/components/auth-provider";
import { DisplayControls } from "@/components/display-controls";
import { FullscreenButton } from "@/components/fullscreen-button";
import { useApi, useLive } from "@/components/live";
import { Button, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link, usePathname, useRouter } from "@/i18n/routing";
import type { Alert, Paged } from "@/lib/types";

const NAV_ITEMS = [
  { href: "/", label: msg("Overview"), icon: LayoutDashboard },
  { href: "/house", label: msg("House"), icon: Home },
  { href: "/poultry", label: msg("Poultry"), icon: Bird },
  { href: "/hydroponics", label: msg("Hydroponics"), icon: Sprout },
  { href: "/irrigation", label: msg("Irrigation"), icon: Droplets },
  { href: "/schedules", label: msg("Schedules"), icon: CalendarClock },
  { href: "/alerts", label: msg("Alerts"), icon: Bell },
] as const;

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, status, retry, logout, lang, setLang, tr } = useAuth();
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
      <div className="grid min-h-screen place-items-center bg-background p-6">
        <div className="flex items-center gap-3 text-sm text-muted-foreground">
          <div className="size-5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          {tr("Loading...")}
        </div>
      </div>
    );
  }

  if (status === "unreachable" && !isAuthPage) {
    return (
      <div className="grid min-h-screen place-items-center bg-background p-6">
        <div className="max-w-sm rounded-2xl border border-zinc-200 bg-white p-6 text-center shadow-sm">
          <WifiOff className="mx-auto size-8 text-danger" />
          <h1 className="mt-3 text-base font-semibold">{tr("No connection to the server.")}</h1>
          <Button className="mt-4" onClick={retry}>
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
      {/* RMS-BMC Mobile style TopBar: Brand + Centered Segmented Nav + Display/Lang/Fullscreen Controls (No user info) */}
      <header className="sticky top-0 z-30 border-b border-zinc-200/90 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-x-3 gap-y-2 px-3 py-2.5 sm:px-6 lg:min-h-16 lg:flex-nowrap lg:py-0">
          {/* Brand + Live status */}
          <div className="flex min-w-0 shrink-0 items-center gap-2.5">
            <Link href="/" className="flex min-w-0 items-center gap-2.5 rounded-lg text-left">
              <span className="relative flex size-9 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
                <Sprout className="size-4" aria-hidden />
                <span
                  aria-hidden="true"
                  className={cn(
                    "absolute -right-0.5 -top-0.5 size-2.5 rounded-full border-2 border-white",
                    connected ? "bg-emerald-500" : "bg-rose-500"
                  )}
                />
              </span>
              <span className="min-w-0 leading-tight">
                <span className="block truncate text-sm font-bold tracking-tight text-zinc-950">SHF</span>
                <span className="block truncate text-[11px] font-medium text-zinc-500">{tr("Smart Home and Farm")}</span>
              </span>
            </Link>

            <span
              className={cn(
                "hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium 2xl:inline-flex",
                connected ? "border-emerald-200 bg-emerald-50/80 text-emerald-900" : "border-rose-200 bg-rose-50 text-rose-800"
              )}
            >
              <span className={cn("size-1.5 rounded-full", connected ? "bg-emerald-600" : "bg-rose-500")} />
              <span>{connected ? tr("Live") : tr("Offline")}</span>
            </span>
          </div>

          {/* Center segmented navigation — Smart Home & Farm views only */}
          <nav
            aria-label={tr("Navigation")}
            className="no-scrollbar order-last flex w-full shrink-0 items-center gap-1 overflow-x-auto rounded-xl border border-zinc-200/70 bg-zinc-100 p-1 lg:order-none lg:w-auto"
          >
            {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
              const on = isActive(href);
              return (
                <Link
                  key={href}
                  href={href}
                  className={cn(
                    "flex min-h-[36px] shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-medium transition-all sm:px-3 sm:text-sm",
                    on ? "bg-primary text-primary-foreground shadow-sm" : "text-zinc-600 hover:text-zinc-950"
                  )}
                >
                  <Icon className="size-3.5 shrink-0" aria-hidden />
                  <span>{tr(label)}</span>
                  {href === "/alerts" && alertCount > 0 && (
                    <span
                      className={cn(
                        "shrink-0 rounded-full px-1.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums",
                        on ? "bg-white text-primary" : "bg-rose-600 text-white"
                      )}
                    >
                      {alertCount}
                    </span>
                  )}
                </Link>
              );
            })}
          </nav>

          {/* Right compact controls (Language, Theme/Font, Fullscreen, Sign out icon only) */}
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <div
              role="group"
              aria-label={tr("Language")}
              className="inline-flex items-center rounded-xl border border-zinc-200 bg-white p-0.5 shadow-sm"
            >
              <span className="hidden pl-2 pr-1 text-zinc-400 sm:inline-flex">
                <Languages className="size-3.5" aria-hidden />
              </span>
              <button
                type="button"
                onClick={() => setLang("en")}
                aria-pressed={lang === "en"}
                className={cn(
                  "min-h-[34px] rounded-lg px-2.5 py-1 text-xs font-semibold transition-all",
                  lang === "en" ? "bg-primary text-primary-foreground" : "text-zinc-600 hover:text-zinc-950"
                )}
              >
                {"EN"}
              </button>
              <button
                type="button"
                onClick={() => setLang("km")}
                aria-pressed={lang === "km"}
                className={cn(
                  "min-h-[34px] rounded-lg px-2.5 py-1 text-xs font-semibold transition-all",
                  lang === "km" ? "bg-primary text-primary-foreground" : "text-zinc-600 hover:text-zinc-950"
                )}
              >
                {"ខ្មែរ"}
              </button>
            </div>

            <DisplayControls />
            <FullscreenButton />

            <button
              type="button"
              onClick={() => void logout()}
              aria-label={tr("Sign out")}
              className="flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl border border-zinc-200 bg-white px-2.5 text-zinc-600 shadow-sm transition-colors hover:bg-zinc-50 hover:text-zinc-950"
            >
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
      </header>

      {!connected && (
        <div role="alert" className="flex items-center justify-center gap-2 border-b border-rose-200 bg-rose-50 px-4 py-2 text-xs font-medium text-rose-800">
          <WifiOff className="size-4 shrink-0" aria-hidden />
          <span>{tr("Connection lost. Trying to reconnect...")}</span>
        </div>
      )}

      <main className="mx-auto w-full max-w-[1600px] flex-1 px-3 py-5 sm:px-6">{children}</main>
    </div>
  );
}
