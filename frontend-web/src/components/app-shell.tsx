"use client";

import { Bell, BellRing, CalendarClock, ChevronDown, Leaf, LayoutDashboard, LogOut, Menu, PanelLeft, UserCheck, WifiOff, X } from "lucide-react";
import { useSearchParams } from "next/navigation";
import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { DisplaySettings, useDismissPopover } from "@/components/display-settings";
import { Logo } from "@/components/kit";
import { useApi, useLive } from "@/components/live";
import { Button, cn, Tooltip } from "@/components/ui";
import { ROLE_NAMES } from "@/lib/labels";
import { Link, type Locale, usePathname, useRouter } from "@/i18n/routing";
import { msg } from "@/i18n/key";
import { NAV_GROUPS } from "@/lib/nav";
import type { Paged } from "@/lib/types";

const CONTROL = "h-11 rounded-full border border-border/70 bg-card shadow-card";

export function LanguageSwitch({ className }: { className?: string }) {
  const { lang, setLang, tr } = useAuth();
  return (
    <div role="group" aria-label={tr("Language")} className={cn(CONTROL, "flex shrink-0 items-center gap-0.5 p-1", className)}>
      {(["en", "km"] as Locale[]).map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          aria-pressed={lang === l}
          onClick={() => lang !== l && setLang(l)}
          className={cn(
            "h-full cursor-pointer rounded-full px-2.5 text-xs font-semibold transition-colors sm:px-3",
            lang === l ? "bg-primary text-primary-foreground shadow-sm" : "text-muted-foreground hover:bg-accent hover:text-foreground"
          )}
        >
          {l === "en" ? "English" : "ខ្មែរ"}
        </button>
      ))}
    </div>
  );
}

function FullPage({ children }: { children: React.ReactNode }) {
  return <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background p-6 text-center">{children}</div>;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, status, retry, tr } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const search = useSearchParams();
  const here = search.size ? `${pathname}?${search}` : pathname;
  const isLogin = pathname === "/login";
  const isPassword = pathname === "/change-password";

  let target: string | null = null;
  if (status === "ready") {
    if (!user) target = isLogin ? null : `/login?next=${encodeURIComponent(here)}`;
    else if (user.must_change_password) target = isPassword ? null : "/change-password";
    else if (isLogin || isPassword) {
      const next = search.get("next") ?? "/";
      target = /^\/(?![/\\])/.test(next) ? next : "/"; // only a path inside this app
    }
  }
  const locale = user && isLogin ? user.preferred_lang : undefined; // the saved language applies at sign-in (FR-I18N-03)
  useEffect(() => {
    if (target) router.replace(target, locale ? { locale } : undefined);
  }, [target, locale, router]);

  if (status === "unreachable")
    return (
      <FullPage>
        <span className="grid size-16 place-items-center rounded-full bg-danger-soft text-danger">
          <WifiOff className="size-7" />
        </span>
        <p className="text-base font-semibold">{tr("The server cannot be reached.")}</p>
        <Button onClick={retry}>{tr("Try again")}</Button>
      </FullPage>
    );
  if (status === "loading" || target)
    return (
      <FullPage>
        <span role="status" aria-label={tr("Loading")} className="grid size-16 animate-pulse place-items-center rounded-2xl bg-hero text-leaf shadow-card">
          <Leaf className="size-8 fill-current" />
        </span>
      </FullPage>
    );
  if (isLogin || isPassword) return <>{children}</>;
  return <Shell>{children}</Shell>;
}

function Nav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const { can, tr } = useAuth();
  const pathname = usePathname();
  return (
    <nav aria-label={tr("Menu")} className="scrollbar-thin flex-1 overflow-y-auto px-3 pb-4">
      {NAV_GROUPS.filter((g) => can(g.capability)).map((group) => (
        <div key={group.key} className="mt-4 first:mt-2">
          {collapsed ? (
            <div className="mx-2 mb-1 h-px bg-sidebar-border" />
          ) : (
            <p className="px-3 py-1.5 text-xs font-semibold text-sidebar-foreground/75">{tr(group.label)}</p>
          )}
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const active = isActive(pathname, item.href);
              return (
                <li key={item.href}>
                  <Tooltip content={collapsed ? tr(item.label) : undefined} side="right">
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      aria-label={tr(item.label)}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "group relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium lg:min-h-10 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-white",
                        active && "bg-sidebar-accent font-semibold text-white hover:bg-sidebar-accent",
                        collapsed && "justify-center px-0"
                      )}
                    >
                      <item.icon className={cn("size-5 shrink-0 text-sidebar-foreground/75 group-hover:text-white", active && "text-leaf group-hover:text-leaf")} />
                      {!collapsed && <span className="min-w-0 flex-1">{tr(item.label)}</span>}
                    </Link>
                  </Tooltip>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

const isActive = (path: string, href: string) => (href === "/" || href === "/admin" ? path === href : path === href || path.startsWith(`${href}/`));

function Brand({ collapsed }: { collapsed?: boolean }) {
  const { tr } = useAuth();
  return (
    // The name is only given when no text shows it: a label that differs from the visible text confuses voice control (WCAG 2.5.3)
    <Link href="/" aria-label={collapsed ? tr("Smart Home and Farm") : undefined} className="flex min-w-0 items-center gap-3 rounded-lg focus-visible:outline-white">
      <Logo />
      {!collapsed && (
        <span className="min-w-0 leading-tight">
          <span className="block text-base font-bold text-white">SHF</span>
          <span className="block text-xs text-sidebar-foreground">{tr("Smart Home and Farm")}</span>
        </span>
      )}
    </Link>
  );
}

const TABS = [
  { href: "/", label: msg("Dashboard"), icon: LayoutDashboard },
  { href: "/schedules", label: msg("Schedules"), icon: CalendarClock },
  { href: "/alerts", label: msg("Alerts"), icon: BellRing },
];

/** The main places under the thumb, on phones and tablets. */
function BottomNav({ count, menuOpen, onMenu }: { count: number; menuOpen: boolean; onMenu: () => void }) {
  const { tr } = useAuth();
  const pathname = usePathname();
  const tab = (icon: React.ReactNode, label: string, active: boolean) => (
    <>
      <span className={cn("relative grid h-8 w-16 place-items-center rounded-full transition-colors", active && "bg-accent text-primary")}>{icon}</span>
      <span className={cn("max-w-full truncate px-1 text-xs", active ? "font-bold text-foreground" : "font-medium text-muted-foreground")}>{tr(label)}</span>
    </>
  );
  const box = "flex min-h-[3.75rem] w-full cursor-pointer flex-col items-center justify-center gap-0.5 rounded-lg text-muted-foreground";
  return (
    <nav aria-label={tr("Main")} className="fixed inset-x-0 bottom-0 z-30 border-t border-border/70 bg-card/95 px-2 pb-[env(safe-area-inset-bottom)] shadow-[0_-6px_24px_-12px_rgb(0_0_0/0.18)] backdrop-blur lg:hidden">
      <ul className="mx-auto grid max-w-lg grid-cols-4 py-1">
        {TABS.map((t) => {
          const active = isActive(pathname, t.href);
          return (
            <li key={t.href} className="min-w-0">
              <Link href={t.href} aria-current={active ? "page" : undefined} className={box}>
                {tab(
                  <>
                    <t.icon className="size-5" />
                    {t.href === "/alerts" && count > 0 && (
                      <span className="absolute -top-0.5 right-2.5 grid min-w-5 place-items-center rounded-full bg-destructive px-1 text-[11px] font-bold text-white">{count > 99 ? "99+" : count}</span>
                    )}
                  </>,
                  t.label,
                  active
                )}
              </Link>
            </li>
          );
        })}
        <li className="min-w-0">
          <button type="button" aria-expanded={menuOpen} onClick={onMenu} className={box}>
            {tab(<Menu className="size-5" />, msg("Menu"), menuOpen)}
          </button>
        </li>
      </ul>
    </nav>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  const { user, can, tr, logout } = useAuth();
  const { connected } = useLive();
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [menu, setMenu] = useState(false);
  const menuRef = useDismissPopover(menu, useCallback(() => setMenu(false), []));
  const alerts = useApi<Paged<{ severity: string }>>("/alerts?page_size=1", ["alert."]);
  const count = alerts.data?.total ?? 0;

  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawer]);

  if (!user) return null;
  const current = NAV_GROUPS.flatMap((g) => g.items).find((i) => isActive(pathname, i.href));
  const allowed = !pathname.startsWith("/admin") || can("admin");

  return (
    <div className="flex min-h-screen bg-background">
      <aside className={cn("sticky top-0 hidden h-screen shrink-0 py-3 pl-3 text-sidebar-foreground transition-[width] lg:block", collapsed ? "w-[5.25rem]" : "w-[17rem]")}>
        <div className="flex h-full flex-col overflow-hidden rounded-2xl bg-hero-tall shadow-card">
          <div className={cn("flex shrink-0 items-center px-4 pt-5 pb-3", collapsed && "justify-center px-0")}>
            <Brand collapsed={collapsed} />
          </div>
          <Nav collapsed={collapsed} />
        </div>
      </aside>

      {drawer && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setDrawer(false)} aria-hidden />
          <aside role="dialog" aria-modal="true" aria-label={tr("Menu")} className="rise relative flex h-full w-80 max-w-[88vw] flex-col rounded-r-2xl bg-hero-tall text-sidebar-foreground shadow-2xl">
            <div className="flex items-center justify-between gap-2 px-4 pt-4 pb-2">
              <Brand />
              <button type="button" autoFocus onClick={() => setDrawer(false)} aria-label={tr("Close menu")} className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-full bg-white/10 text-white hover:bg-white/20 focus-visible:outline-white">
                <X className="size-5" />
              </button>
            </div>
            <Nav collapsed={false} onNavigate={() => setDrawer(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex min-h-screen flex-1 flex-col">
          <header className="sticky top-0 z-30 flex min-h-[4.5rem] shrink-0 items-center gap-2 bg-background/90 px-4 backdrop-blur sm:px-5 lg:px-8">
            <Link href="/" aria-label={tr("Smart Home and Farm")} className="rounded-lg lg:hidden">
              <Logo className="bg-hero" />
            </Link>
            <button
              type="button"
              onClick={() => setCollapsed(!collapsed)}
              aria-label={collapsed ? tr("Expand sidebar") : tr("Collapse sidebar")}
              className="-ml-2 hidden size-11 cursor-pointer place-items-center rounded-lg text-muted-foreground hover:bg-accent lg:grid"
            >
              <PanelLeft className="size-5" />
            </button>
            <span className="hidden min-w-0 truncate text-sm font-semibold text-muted-foreground md:block">{current ? tr(current.label) : tr("My profile")}</span>
            <div className="flex-1" />

            <LanguageSwitch />
            <Link
              href="/alerts"
              aria-label={tr("Active alerts: {count}", { count })}
              className={cn(CONTROL, "relative grid w-11 shrink-0 place-items-center hover:bg-accent/60", count > 0 && "border-danger/40 text-danger")}
            >
              <Bell className="size-4" />
              {count > 0 && (
                <span className="absolute -top-1 -right-1 grid min-w-5 place-items-center rounded-full bg-destructive px-1 text-[11px] font-semibold text-white">{count > 99 ? "99+" : count}</span>
              )}
            </Link>
            <div className="relative shrink-0" ref={menuRef}>
              <button
                type="button"
                aria-expanded={menu}
                onClick={() => setMenu(!menu)}
                className={cn(CONTROL, "flex cursor-pointer items-center gap-2 px-1 hover:bg-accent/60 xl:pr-3")}
              >
                <span aria-hidden className="grid size-9 place-items-center rounded-full bg-gradient-to-br from-primary to-primary/80 text-sm font-bold text-primary-foreground">
                  {[...user.display_name].slice(0, 1).join("").toUpperCase()}
                </span>
                <span className="sr-only xl:not-sr-only xl:block xl:max-w-40 xl:truncate xl:text-sm xl:font-semibold">{user.display_name}</span>
                <span className="sr-only">{tr("Account and display")}</span>
                <ChevronDown className="hidden size-4 text-muted-foreground xl:block" />
              </button>
              {menu && (
                <div className="rise absolute right-0 z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-border bg-popover text-popover-foreground shadow-xl">
                  <div className="bg-accent/60 px-4 py-3.5">
                    <p className="truncate text-sm font-semibold">{user.display_name}</p>
                    <p className="truncate text-xs text-muted-foreground">
                      @{user.username} · {tr(ROLE_NAMES[user.role])}
                    </p>
                  </div>
                  <DisplaySettings />
                  <div className="border-t border-border p-1.5">
                    <Link href="/profile" onClick={() => setMenu(false)} className="flex min-h-11 items-center gap-2.5 rounded-lg px-3 text-sm hover:bg-accent">
                      <UserCheck className="size-4 text-primary" />
                      {tr("My profile")}
                    </Link>
                    <button type="button" onClick={() => void logout()} className="flex min-h-11 w-full cursor-pointer items-center gap-2.5 rounded-lg px-3 text-sm text-danger hover:bg-danger-soft">
                      <LogOut className="size-4" />
                      {tr("Sign out")}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </header>

          {!connected && (
            <div role="alert" className="sticky top-[4.5rem] z-20 mx-4 flex items-center gap-3 rounded-xl border border-danger/30 bg-danger-soft px-4 py-3 text-sm font-semibold text-danger shadow-card sm:mx-5 lg:mx-8">
              <WifiOff className="size-4 shrink-0" />
              {tr("No connection. The values may be old, and controls are disabled until the connection returns.")}
            </div>
          )}
          <main className="mx-auto w-full min-w-0 max-w-[100rem] flex-1 px-4 pt-3 pb-28 sm:px-5 lg:px-8 lg:pb-10">
            {allowed ? children : <p className="py-16 text-center text-sm text-muted-foreground">{tr("You do not have permission to open this page.")}</p>}
          </main>
        </div>
      </div>
      <BottomNav count={count} menuOpen={drawer} onMenu={() => setDrawer(true)} />
    </div>
  );
}
