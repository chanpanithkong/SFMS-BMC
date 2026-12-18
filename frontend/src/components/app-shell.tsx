"use client";

import {
  Bell,
  Bird,
  CalendarClock,
  Droplets,
  Eye,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  RefreshCw,
  Sprout,
  Sun,
  User as UserIcon,
  WifiOff,
  X,
} from "lucide-react";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { useLive } from "@/components/live";
import { Badge, Button, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { Link, usePathname, useRouter } from "@/i18n/routing";
import { ROLE_NAMES } from "@/lib/labels";

const NAV_ITEMS = [
  { href: "/", label: msg("Dashboard"), icon: LayoutDashboard },
  { href: "/house", label: msg("House"), icon: Home },
  { href: "/poultry", label: msg("Poultry"), icon: Bird },
  { href: "/hydroponics", label: msg("Hydroponics"), icon: Sprout },
  { href: "/irrigation", label: msg("Irrigation"), icon: Droplets },
  { href: "/schedules", label: msg("Schedules"), icon: CalendarClock },
  { href: "/alerts", label: msg("Alerts"), icon: Bell },
  { href: "/profile", label: msg("My profile"), icon: UserIcon },
] as const;

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, status, retry, logout, lang, setLang, tr } = useAuth();
  const { connected } = useLive();
  const pathname = usePathname();
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);
  const [dark, setDark] = useState(false);

  const isAuthPage = pathname === "/login" || pathname === "/change-password";

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("shf-viewer-theme") : null;
    const isDark = saved === "dark";
    setDark(isDark);
    document.documentElement.dataset.theme = isDark ? "dark" : "light";
  }, []);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.dataset.theme = next ? "dark" : "light";
    localStorage.setItem("shf-viewer-theme", next ? "dark" : "light");
  };

  useEffect(() => {
    setMenuOpen(false);
  }, [pathname]);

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
        <div className="max-w-sm rounded-xl border border-border bg-card p-6 text-center shadow-sm">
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

  const active = (href: string) => (href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`));

  const navContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-sidebar-border px-4 py-4">
        <Link href="/" className="flex items-center gap-2.5 font-semibold tracking-tight text-foreground">
          <span className="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <Sprout className="size-5" aria-hidden />
          </span>
          <span className="leading-tight">
            <span className="block text-sm font-semibold">SHF</span>
            <span className="block text-xs font-normal text-muted-foreground">{tr("Viewer")}</span>
          </span>
        </Link>
        <button
          type="button"
          className="flex size-10 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted lg:hidden"
          onClick={() => setMenuOpen(false)}
          aria-label={tr("Close")}
        >
          <X className="size-5" />
        </button>
      </div>

      <nav aria-label={tr("Navigation")} className="flex-1 space-y-1 overflow-y-auto p-3">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={cn(
              "flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              active(href)
                ? "bg-sidebar-accent text-sidebar-accent-foreground"
                : "text-sidebar-foreground hover:bg-muted hover:text-foreground"
            )}
          >
            <Icon className="size-4 shrink-0" aria-hidden />
            <span>{tr(label)}</span>
          </Link>
        ))}
      </nav>

      <div className="border-t border-sidebar-border p-3">
        <div className="mb-2 rounded-lg bg-muted/70 px-3 py-2 text-xs">
          <p className="truncate font-medium text-foreground">{user.display_name || user.username}</p>
          <p className="text-muted-foreground">{tr(ROLE_NAMES[user.role] ?? user.role)}</p>
        </div>
        <Button variant="ghost" size="md" className="w-full justify-start text-muted-foreground" onClick={() => void logout()}>
          <LogOut className="size-4" />
          {tr("Sign out")}
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-sidebar-border bg-sidebar lg:block">{navContent}</aside>

      {/* Mobile drawer */}
      {menuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-foreground/30 backdrop-blur-xs" onClick={() => setMenuOpen(false)} aria-hidden />
          <aside className="relative z-10 w-72 max-w-[85vw] border-r border-sidebar-border bg-sidebar shadow-xl">{navContent}</aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex min-h-14 items-center justify-between gap-2 border-b border-border bg-card/90 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              className="flex size-11 items-center justify-center rounded-lg text-foreground hover:bg-muted lg:hidden"
              aria-label={tr("Menu")}
            >
              <Menu className="size-5" />
            </button>
            <Badge tone="blue" className="gap-1.5">
              <Eye className="size-3.5" aria-hidden />
              {tr("Read-only view")}
            </Badge>
          </div>

          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-lg border border-border bg-muted p-0.5" role="group" aria-label={tr("Language")}>
              <button
                type="button"
                onClick={() => setLang("en")}
                className={cn(
                  "min-h-9 rounded-md px-2.5 text-xs font-medium",
                  lang === "en" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                )}
              >
                {"English"}
              </button>
              <button
                type="button"
                onClick={() => setLang("km")}
                className={cn(
                  "min-h-9 rounded-md px-2.5 text-xs font-medium",
                  lang === "km" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                )}
              >
                {"ខ្មែរ"}
              </button>
            </div>
            <button
              type="button"
              onClick={toggleTheme}
              className="flex size-11 items-center justify-center rounded-lg border border-border bg-card text-foreground hover:bg-muted"
              aria-label={dark ? tr("Light") : tr("Dark")}
            >
              {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </button>
          </div>
        </header>

        {!connected && (
          <div role="alert" className="flex items-center justify-center gap-2 border-b border-danger/30 bg-danger-soft px-4 py-2 text-xs font-medium text-danger">
            <WifiOff className="size-4 shrink-0" aria-hidden />
            <span>{tr("Connection lost. Trying to reconnect...")}</span>
          </div>
        )}

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
