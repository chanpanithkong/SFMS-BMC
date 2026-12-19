import type { ZoneType } from "@/lib/types";

export interface ZoneTheme {
  /** Soft card/section background + border */
  cardBg: string;
  /** Icon box tint */
  iconBg: string;
  /** Subtle section banner */
  bannerBg: string;
  /** Filter pill active/inactive accent */
  pillIdle: string;
  /** Default stripe when healthy */
  stripe: string;
}

export const ZONE_THEMES: Record<ZoneType, ZoneTheme> = {
  house: {
    cardBg: "bg-indigo-50/75 border-indigo-200/90",
    iconBg: "bg-indigo-100 text-indigo-800",
    bannerBg: "bg-indigo-50/80 border-indigo-200/80",
    pillIdle: "border-indigo-200 bg-indigo-50/70 text-indigo-900 hover:border-indigo-400",
    stripe: "bg-indigo-600",
  },
  poultry: {
    cardBg: "bg-amber-50/80 border-amber-200/90",
    iconBg: "bg-amber-100 text-amber-800",
    bannerBg: "bg-amber-50/80 border-amber-200/80",
    pillIdle: "border-amber-200 bg-amber-50/70 text-amber-900 hover:border-amber-400",
    stripe: "bg-amber-500",
  },
  hydroponic: {
    cardBg: "bg-emerald-50/75 border-emerald-200/90",
    iconBg: "bg-emerald-100 text-emerald-800",
    bannerBg: "bg-emerald-50/80 border-emerald-200/80",
    pillIdle: "border-emerald-200 bg-emerald-50/70 text-emerald-900 hover:border-emerald-400",
    stripe: "bg-emerald-600",
  },
  irrigation: {
    cardBg: "bg-sky-50/80 border-sky-200/90",
    iconBg: "bg-sky-100 text-sky-800",
    bannerBg: "bg-sky-50/80 border-sky-200/80",
    pillIdle: "border-sky-200 bg-sky-50/70 text-sky-900 hover:border-sky-400",
    stripe: "bg-sky-600",
  },
};
