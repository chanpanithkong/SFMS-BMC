// Navigation config — the ONLY file to edit when adding modules to the sidebar.
// Generated/maintained from the SRS "Screen Inventory and Application Sitemap" (Section 14.3)
// and "Navigation group" table. Labels are English source strings; Khmer comes from
// lib/locales/km.json via tr(). `module` must match a key in backend app/core/rbac.py MODULES.
import type { LucideIcon } from "lucide-react";
import { LayoutDashboard, Users, ShieldCheck, Bell, Settings, ScrollText } from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  module: string;
}

export interface NavGroup {
  key: string;
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    key: "main",
    label: "Main",
    items: [{ href: "/", label: "Dashboard", icon: LayoutDashboard, module: "dashboard" }],
  },
  // __MODULE_NAV_GROUPS__  (insert one group per SRS navigation group here)
  {
    key: "admin",
    label: "Administration",
    items: [
      { href: "/users", label: "Users & Roles", icon: Users, module: "users" },
      { href: "/audit-logs", label: "Audit Log", icon: ScrollText, module: "users" },
      { href: "/notifications", label: "Notifications", icon: Bell, module: "notifications" },
      { href: "/settings", label: "Settings", icon: Settings, module: "settings" },
    ],
  },
];

// Quick-create menu in the top bar. Pages open their create modal when `?create=1` is present.
export const QUICK_ACTIONS: { href: string; label: string; module: string }[] = [
  { href: "/users?create=1", label: "New User", module: "users" },
];

// Global search (Ctrl+K): a query starting with a document prefix jumps to that list page.
export const SEARCH_PREFIX_ROUTES: { prefix: string; href: string }[] = [
  // { prefix: "INV-", href: "/invoices" },
];
// Fallback list page for free-text searches.
export const SEARCH_FALLBACK_ROUTE = "/users";

export const ROLE_BADGE_ICON = ShieldCheck;
