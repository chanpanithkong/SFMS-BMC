"use client";

import { Check, ChevronDown, Palette } from "lucide-react";
import React, { useEffect, useRef, useState } from "react";
import { BAR_BUTTON } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { cn } from "@/components/ui";
import { FONT_SCALES, THEME_PRESETS, useThemePreferences } from "@/lib/theme-preferences";

export function DisplayControls() {
  const { tr } = useAuth();
  const { themeColor, setThemeColor, fontScale, setFontScale } = useThemePreferences();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const activeTheme = THEME_PRESETS.find((p) => p.id === themeColor) ?? THEME_PRESETS[0];
  const activeFont = FONT_SCALES.find((f) => f.id === fontScale) ?? FONT_SCALES[3];

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={tr("Theme Color")}
        className={cn("inline-flex gap-1.5", BAR_BUTTON)}
      >
        <span className="size-3.5 shrink-0 rounded-full border-2 border-white/80" style={{ backgroundColor: activeTheme.swatch }} />
        <Palette className="hidden size-3.5 sm:block" aria-hidden />
        <ChevronDown className="hidden size-3.5 sm:block" aria-hidden />
      </button>

      {open && (
        <div className="fixed inset-x-4 top-20 z-50 sm:absolute sm:inset-x-auto sm:top-auto sm:right-0 rise sm:mt-2 sm:w-72 space-y-4 rounded-xl border border-border bg-popover p-4 text-popover-foreground shadow-xl">
          <div>
            <p className="mb-2 text-sm font-semibold">{tr("Theme Color")}</p>
            <div className="grid grid-cols-5 gap-2">
              {THEME_PRESETS.map((preset) => {
                const selected = preset.id === themeColor;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => setThemeColor(preset.id)}
                    aria-label={tr(preset.label)}
                    aria-pressed={selected}
                    className={`flex items-center min-h-11 cursor-pointer justify-center rounded-lg border p-1 transition-all ${
                      selected ? "border-primary bg-accent shadow-sm" : "border-border hover:border-primary/40"
                    }`}
                  >
                    <span
                      className="flex size-6 items-center justify-center rounded-full border border-black/15"
                      style={{ backgroundColor: preset.swatch }}
                    >
                      {selected && <Check className="size-3.5 text-white" />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="border-t border-border pt-3">
            <div className="mb-2 flex items-center justify-between">
              <p className="text-sm font-semibold">{tr("Font Size")}</p>
              <span className="font-mono text-xs text-muted-foreground tabular-nums">{activeFont.percent}</span>
            </div>
            <div className="grid grid-cols-4 gap-1.5">
              {FONT_SCALES.map((opt) => {
                const selected = opt.id === fontScale;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setFontScale(opt.id)}
                    aria-pressed={selected}
                    className={`min-h-11 rounded-lg border px-2 py-1 text-xs font-semibold transition-colors ${
                      selected ? "border-primary bg-primary text-primary-foreground" : "border-input bg-card hover:bg-accent"
                    }`}
                  >
                    {opt.shortLabel}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
