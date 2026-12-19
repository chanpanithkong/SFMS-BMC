"use client";

import { Check, ChevronDown, Palette } from "lucide-react";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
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
        className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-2.5 text-zinc-700 shadow-sm transition-colors hover:bg-zinc-50"
      >
        <span className="size-3.5 shrink-0 rounded-full border border-black/15" style={{ backgroundColor: activeTheme.swatch }} />
        <Palette className="hidden size-3.5 text-zinc-500 sm:block" aria-hidden />
        <ChevronDown className="size-3.5 text-zinc-400" aria-hidden />
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-64 space-y-3 rounded-2xl border border-zinc-200 bg-white p-3.5 shadow-xl">
          <div>
            <p className="mb-2 text-xs font-semibold text-zinc-700">{tr("Theme Color")}</p>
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
                    className={`flex items-center justify-center rounded-xl border p-1.5 transition-all ${
                      selected ? "border-primary bg-accent shadow-sm" : "border-zinc-200 hover:border-zinc-400"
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

          <div className="border-t border-zinc-200 pt-2.5">
            <div className="mb-2 flex items-center justify-between">
              <p className="text-xs font-semibold text-zinc-700">{tr("Font Size")}</p>
              <span className="font-mono text-[11px] text-zinc-500 tabular-nums">{activeFont.percent}</span>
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
                    className={`min-h-[34px] rounded-lg border px-2 py-1 text-xs font-semibold transition-colors ${
                      selected ? "border-primary bg-primary text-primary-foreground" : "border-zinc-200 bg-white text-zinc-700 hover:border-zinc-400"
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
