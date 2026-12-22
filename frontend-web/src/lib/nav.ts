// Navigation: the only file to edit when adding pages to the sidebar (SRS section 4.1).
import type { LucideIcon } from "lucide-react";
import { Activity, BellRing, CalendarClock, Cctv, Cpu, Droplets, Egg, Gauge, House, LayoutDashboard, MapPinned, ScrollText, SlidersHorizontal, Sprout, Users } from "lucide-react";
import { msg } from "@/i18n/key";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

export interface NavGroup {
  key: string;
  label: string;
  capability: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    key: "main",
    label: msg("Main"),
    capability: "view",
    items: [
      { href: "/", label: msg("Dashboard"), icon: LayoutDashboard },
      { href: "/house", label: msg("House"), icon: House },
      { href: "/poultry", label: msg("Poultry"), icon: Egg },
      { href: "/hydroponics", label: msg("Hydroponics"), icon: Sprout },
      { href: "/irrigation", label: msg("Irrigation"), icon: Droplets },
      { href: "/cameras", label: msg("Cameras"), icon: Cctv },
      { href: "/schedules", label: msg("Schedules"), icon: CalendarClock },
      // __MODULE_NAV_ITEMS__
      { href: "/alerts", label: msg("Alerts"), icon: BellRing },
    ],
  },
  {
    key: "admin",
    label: msg("Administration"),
    capability: "admin",
    items: [
      { href: "/admin", label: msg("Overview"), icon: Gauge },
      { href: "/admin/devices", label: msg("Devices"), icon: Cpu },
      { href: "/admin/zones", label: msg("Zones"), icon: MapPinned },
      { href: "/admin/cameras", label: msg("Cameras"), icon: Cctv },
      { href: "/admin/alert-rules", label: msg("Alert rules"), icon: SlidersHorizontal },
      { href: "/admin/users", label: msg("Users"), icon: Users },
      { href: "/admin/audit-log", label: msg("Audit log"), icon: ScrollText },
      { href: "/admin/system", label: msg("System health"), icon: Activity },
    ],
  },
];
