"use client";

import { Bell, ChevronDown, ChevronRight, Loader2, LogOut, Menu, PanelLeft, Sprout, UserCheck, WifiOff, X } from "lucide-react";
import { useSearchParams } from "next/navigation";
import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { DisplaySettings, useDismissPopover } from "@/components/display-settings";
import { useApi, useLive } from "@/components/live";
import { Button, cn, Tooltip } from "@/components/ui";
import { ROLE_NAMES } from "@/lib/labels";
import { Link, type Locale, usePathname, useRouter } from "@/i18n/routing";
import { NAV_GROUPS } from "@/lib/nav";
import type { Paged } from "@/lib/types";

const CONTROL = "h-11 rounded-full border border-border bg-card shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]";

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
        <WifiOff className="size-8 text-danger" />
        <p className="text-sm">{tr("The server cannot be reached.")}</p>
        <Button onClick={retry}>{tr("Try again")}</Button>
      </FullPage>
    );
  if (status === "loading" || target)
    return (
      <FullPage>
        <Loader2 className="size-6 animate-spin text-primary" aria-label={tr("Loading")} />
      </FullPage>
    );
  if (isLogin || isPassword) return <>{children}</>;
  return <Shell>{children}</Shell>;
}

function Nav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const { can, tr } = useAuth();
  const pathname = usePathname();
  return (
    <nav aria-label={tr("Menu")} className="scrollbar-thin flex-1 overflow-y-auto px-2 pt-3 pb-3">
      {NAV_GROUPS.filter((g) => can(g.capability)).map((group) => (
        <div key={group.key} className="mt-3 first:mt-1">
          {collapsed ? (
            <div className="mx-2 mb-1 h-px bg-sidebar-border" />
          ) : (
            <p className="px-2.5 py-1.5 text-xs font-semibold tracking-wider text-muted-foreground uppercase">{tr(group.label)}</p>
          )}
          <ul className="mt-1 space-y-1">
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
                        "group relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                        active && "bg-card font-medium text-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.06)] ring-1 ring-sidebar-border hover:bg-card",
                        collapsed && "justify-center px-0"
                      )}
                    >
                      <item.icon className={cn("size-[18px] shrink-0 text-muted-foreground", active && "text-primary")} />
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
    <Link href="/" aria-label={collapsed ? tr("Smart Home and Farm") : undefined} className="flex min-w-0 items-center gap-3 rounded-lg">
      <span aria-hidden className="relative grid size-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary to-primary/75 text-primary-foreground shadow-sm ring-1 ring-primary/20">
        <Sprout className="size-4" />
        <span className="absolute -right-0.5 -bottom-0.5 size-2.5 rounded-full border-2 border-sidebar bg-gold" aria-hidden />
      </span>
      {!collapsed && (
        <span className="min-w-0 leading-tight">
          <span className="block text-sm font-semibold text-foreground">SHF</span>
          <span className="block text-xs text-muted-foreground">{tr("Smart Home and Farm")}</span>
        </span>
      )}
    </Link>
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
    <div className="flex min-h-screen bg-sidebar">
      <aside className={cn("sticky top-0 hidden h-screen shrink-0 flex-col text-sidebar-foreground transition-[width] lg:flex", collapsed ? "w-16" : "w-64")}>
        <div className={cn("flex min-h-16 shrink-0 items-center border-b border-sidebar-border px-3", collapsed && "justify-center px-0")}>
          <Brand collapsed={collapsed} />
        </div>
        <Nav collapsed={collapsed} />
      </aside>

      {drawer && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setDrawer(false)} aria-hidden />
          <aside role="dialog" aria-modal="true" aria-label={tr("Menu")} className="relative flex h-full w-72 max-w-[85vw] flex-col bg-sidebar text-sidebar-foreground shadow-xl">
            <div className="flex min-h-16 items-center justify-between gap-2 border-b border-sidebar-border px-3">
              <Brand />
              <button type="button" autoFocus onClick={() => setDrawer(false)} aria-label={tr("Close menu")} className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-lg hover:bg-sidebar-accent">
                <X className="size-5" />
              </button>
            </div>
            <Nav collapsed={false} onNavigate={() => setDrawer(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col lg:py-2 lg:pr-2">
        <div className="flex min-h-screen flex-1 flex-col border-border bg-background lg:min-h-[calc(100vh-1rem)] lg:rounded-xl lg:border lg:shadow-[0_1px_3px_0_rgb(0_0_0/0.05)]">
          <header className="sticky top-0 z-30 flex min-h-16 shrink-0 items-center gap-2 border-b border-border bg-background/95 px-2 backdrop-blur sm:px-4 lg:rounded-t-xl">
            <button type="button" onClick={() => setDrawer(true)} aria-label={tr("Open menu")} className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-lg text-muted-foreground hover:bg-accent lg:hidden">
              <Menu className="size-5" />
            </button>
            <button
              type="button"
              onClick={() => setCollapsed(!collapsed)}
              aria-label={collapsed ? tr("Expand sidebar") : tr("Collapse sidebar")}
              className="hidden size-9 cursor-pointer place-items-center rounded-lg text-muted-foreground hover:bg-accent lg:grid"
            >
              <PanelLeft className="size-4" />
            </button>
            <span className="hidden min-w-0 items-center gap-1.5 text-sm md:flex">
              <ChevronRight className="size-3.5 shrink-0 text-muted-foreground" />
              <span className="truncate font-medium">{current ? tr(current.label) : tr("My profile")}</span>
            </span>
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
                <span aria-hidden className="grid size-9 place-items-center rounded-full bg-gradient-to-br from-primary to-primary/80 text-xs font-semibold text-primary-foreground">
                  {[...user.display_name].slice(0, 1).join("").toUpperCase()}
                </span>
                <span className="sr-only xl:not-sr-only xl:block xl:max-w-40 xl:truncate xl:text-sm xl:font-semibold">{user.display_name}</span>
                <span className="sr-only">{tr("Account and display")}</span>
                <ChevronDown className="hidden size-4 text-muted-foreground xl:block" />
              </button>
              {menu && (
                <div className="absolute right-0 z-50 mt-2 w-72 max-w-[calc(100vw-1rem)] overflow-hidden rounded-xl border border-border bg-popover text-popover-foreground shadow-xl">
                  <div className="bg-accent/50 px-3.5 py-3">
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
            <div role="alert" className="sticky top-16 z-20 flex items-center gap-2 border-b border-danger/30 bg-danger-soft px-4 py-2.5 text-sm font-medium text-danger">
              <WifiOff className="size-4 shrink-0" />
              {tr("No connection. The values may be old, and controls are disabled until the connection returns.")}
            </div>
          )}
          <main className="min-w-0 flex-1 px-3 py-5 sm:px-5 lg:px-8">
            {allowed ? children : <p className="py-16 text-center text-sm text-muted-foreground">{tr("You do not have permission to open this page.")}</p>}
          </main>
        </div>
      </div>
    </div>
  );
}
