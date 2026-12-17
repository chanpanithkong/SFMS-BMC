import { useMemo } from "react";
import { useAuth } from "@/components/auth-provider";

// Many browsers have no Khmer dates, so the month names are here
const KM_MONTHS = ["មករា", "កុម្ភៈ", "មីនា", "មេសា", "ឧសភា", "មិថុនា", "កក្កដា", "សីហា", "កញ្ញា", "តុលា", "វិច្ឆិកា", "ធ្នូ"];

/** Dates in GMT+7, 24-hour time and Western digits in both languages (FR-I18N-08). */
export function useFormat() {
  const { lang, tr } = useAuth();
  return useMemo(() => {
    const make = (options: Intl.DateTimeFormatOptions) => {
      const format = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Phnom_Penh", hourCycle: "h23", ...options });
      const month = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Phnom_Penh", month: "numeric" });
      return (value: string | number | null | undefined) => {
        if (!value) return "–";
        const date = new Date(value);
        if (lang !== "km") return format.format(date);
        return format
          .formatToParts(date)
          .map((p) => (p.type === "month" ? KM_MONTHS[Number(month.format(date)) - 1] : p.value))
          .join("");
      };
    };
    return {
      dateTime: make({ day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }),
      date: make({ day: "numeric", month: "short", year: "numeric" }),
      day: make({ day: "numeric", month: "short" }),
      time: make({ hour: "2-digit", minute: "2-digit" }),
      seconds: make({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      number: (value: number | null | undefined, digits = 1) => (value === null || value === undefined ? "–" : value.toFixed(digits)),
      duration: (total: number) => {
        const s = Math.max(0, Math.round(total));
        if (s < 60) return tr("{n} s", { n: s });
        if (s < 3600) return tr("{n} min", { n: Math.ceil(s / 60) });
        if (s < 86400) return tr("{h} h {m} min", { h: Math.floor(s / 3600), m: Math.floor((s % 3600) / 60) });
        return tr("{d} d {h} h", { d: Math.floor(s / 86400), h: Math.floor((s % 86400) / 3600) });
      },
    };
  }, [lang, tr]);
}
