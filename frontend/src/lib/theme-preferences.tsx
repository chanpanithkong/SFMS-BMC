"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { msg } from "@/i18n/key";

export type ThemeColorId = "emerald" | "ocean" | "amber" | "rose" | "indigo";
export type FontScaleId = "sm" | "md" | "lg" | "xl";

export interface ThemePreset {
  id: ThemeColorId;
  label: string;
  swatch: string;
  bgPreview: string;
}

export interface FontScaleOption {
  id: FontScaleId;
  label: string;
  shortLabel: string;
  percent: string;
}

export const THEME_PRESETS: ThemePreset[] = [
  { id: "emerald", label: msg("Emerald"), swatch: "#004e3b", bgPreview: "#f4f4f2" },
  { id: "ocean", label: msg("Ocean"), swatch: "#1e40af", bgPreview: "#f1f5f9" },
  { id: "amber", label: msg("Amber"), swatch: "#9a3412", bgPreview: "#faf7f2" },
  { id: "rose", label: msg("Rose"), swatch: "#9f1239", bgPreview: "#faf5f6" },
  { id: "indigo", label: msg("Indigo"), swatch: "#3730a3", bgPreview: "#f3f4fa" },
];

export const FONT_SCALES: FontScaleOption[] = [
  { id: "sm", label: msg("Small"), shortLabel: "S", percent: "88%" },
  { id: "md", label: msg("Normal"), shortLabel: "M", percent: "100%" },
  { id: "lg", label: msg("Large"), shortLabel: "L", percent: "112%" },
  { id: "xl", label: msg("Extra Large"), shortLabel: "XL", percent: "125%" },
];

const THEME_STORAGE_KEY = "shf.viewer.themeColor";
const FONT_STORAGE_KEY = "shf.viewer.fontScale";

interface ThemePreferencesContextValue {
  themeColor: ThemeColorId;
  fontScale: FontScaleId;
  setThemeColor: (next: ThemeColorId) => void;
  setFontScale: (next: FontScaleId) => void;
}

const ThemePreferencesContext = createContext<ThemePreferencesContextValue>({
  themeColor: "emerald",
  fontScale: "xl",
  setThemeColor: () => {},
  setFontScale: () => {},
});

function isThemeColorId(v: string | null): v is ThemeColorId {
  return v === "emerald" || v === "ocean" || v === "amber" || v === "rose" || v === "indigo";
}

function isFontScaleId(v: string | null): v is FontScaleId {
  return v === "sm" || v === "md" || v === "lg" || v === "xl";
}

function applyRoot(theme: ThemeColorId, font: FontScaleId) {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.posTheme = theme;
  document.documentElement.dataset.fontScale = font;
}

export function ThemePreferencesProvider({ children }: { children: React.ReactNode }) {
  const [themeColor, setThemeColorState] = useState<ThemeColorId>("emerald");
  const [fontScale, setFontScaleState] = useState<FontScaleId>("xl");

  useEffect(() => {
    let nextTheme: ThemeColorId = "emerald";
    let nextFont: FontScaleId = "xl";
    try {
      const savedTheme = localStorage.getItem(THEME_STORAGE_KEY);
      if (isThemeColorId(savedTheme)) nextTheme = savedTheme;
      const savedFont = localStorage.getItem(FONT_STORAGE_KEY);
      if (isFontScaleId(savedFont)) nextFont = savedFont;
    } catch {
      // ignore storage errors
    }
    setThemeColorState(nextTheme);
    setFontScaleState(nextFont);
    applyRoot(nextTheme, nextFont);
  }, []);

  const setThemeColor = useCallback(
    (next: ThemeColorId) => {
      setThemeColorState(next);
      try {
        localStorage.setItem(THEME_STORAGE_KEY, next);
      } catch {
        // ignore
      }
      applyRoot(next, fontScale);
    },
    [fontScale]
  );

  const setFontScale = useCallback(
    (next: FontScaleId) => {
      setFontScaleState(next);
      try {
        localStorage.setItem(FONT_STORAGE_KEY, next);
      } catch {
        // ignore
      }
      applyRoot(themeColor, next);
    },
    [themeColor]
  );

  return (
    <ThemePreferencesContext.Provider value={{ themeColor, fontScale, setThemeColor, setFontScale }}>
      {children}
    </ThemePreferencesContext.Provider>
  );
}

export function useThemePreferences() {
  return useContext(ThemePreferencesContext);
}
