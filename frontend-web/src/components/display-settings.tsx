"use client";

import { Maximize2, Minimize2, Moon, Sun } from "lucide-react";
import React, { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAuth } from "@/components/auth-provider";
import { cn, Tooltip } from "@/components/ui";
import { msg } from "@/i18n/key";

const ACCENTS: Record<string, string> = {
  emerald: "oklch(0.47 0.095 168)",
  blue: "oklch(0.5 0.16 255)",
  violet: "oklch(0.5 0.18 295)",
  amber: "oklch(0.55 0.13 60)",
  rose: "oklch(0.52 0.17 12)",
  slate: "oklch(0.42 0.04 255)",
};

const ACCENT_NAMES: Record<string, string> = {
  emerald: msg("Green"),
  blue: msg("Blue"),
  violet: msg("Violet"),
  amber: msg("Amber"),
  rose: msg("Rose"),
  slate: msg("Grey"),
};

const TEXT_SIZES = [
  { id: "sm", label: msg("Small") },
  { id: "md", label: msg("Default") },
  { id: "lg", label: msg("Large") },
  { id: "xl", label: msg("Extra large") },
] as const;

const textListeners = new Set<() => void>();
const subscribeText = (fn: () => void) => {
  textListeners.add(fn);
  return () => {
    textListeners.delete(fn);
  };
};
const readText = () => (typeof document !== "undefined" ? document.documentElement.getAttribute("data-text") ?? "md" : "md");
const subscribeFullscreen = (fn: () => void) => {
  document.addEventListener("fullscreenchange", fn);
  return () => document.removeEventListener("fullscreenchange", fn);
};
const noopSubscribe = () => () => {};

function savePref(k: string, v: string) {
  try {
    localStorage.setItem(k, v);
  } catch {
    // ignore
  }
}
function loadPref(k: string): string | null {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
}

function setAppearance(k: "theme" | "accent" | "text", v: string) {
  const el = document.documentElement;
  if ((k === "accent" && v === "emerald") || (k === "text" && v === "md")) {
    el.removeAttribute(`data-${k}`);
  } else {
    el.setAttribute(`data-${k}`, v);
  }
  savePref(`app.${k}`, v);
  textListeners.forEach((fn) => fn());
}

export function DisplaySettings() {
  const { tr } = useAuth();
  const size = useSyncExternalStore(subscribeText, readText, () => "md");
  const full = useSyncExternalStore(subscribeFullscreen, () => !!document.fullscreenElement, () => false);
  const fsSupported = useSyncExternalStore(noopSubscribe, () => !!document.fullscreenEnabled, () => false);
  const [theme, setTheme] = useState(() => loadPref("app.theme") ?? "light");
  const [accent, setAccent] = useState(() => loadPref("app.accent") ?? "emerald");

  const seg = "flex rounded-lg border border-border bg-muted/40 p-0.5";
  const opt = (on: boolean) =>
    cn(
      "flex min-h-7 cursor-pointer items-center gap-1 rounded-md px-2 text-xs font-medium transition-colors",
      on ? "bg-card text-foreground shadow-sm ring-1 ring-border" : "text-muted-foreground hover:text-foreground"
    );

  return (
    <div className="space-y-2 px-3.5 py-2.5">
      <p className="text-[10.5px] font-semibold tracking-wider text-muted-foreground uppercase">{tr("Display")}</p>
      <div className="flex items-center justify-between gap-3">
        <span className="text-[13px] text-muted-foreground">{tr("Theme")}</span>
        <div className={seg}>
          {([
            ["light", msg("Light"), Sun],
            ["dark", msg("Dark"), Moon],
          ] as const).map(([v, l, I]) => (
            <Tooltip key={v} content={tr(l)} side="top">
              <button
                type="button"
                aria-pressed={theme === v}
                className={opt(theme === v)}
                onClick={() => {
                  setAppearance("theme", v);
                  setTheme(v);
                }}
              >
                <I className="size-3.5" />
                {tr(l)}
              </button>
            </Tooltip>
          ))}
        </div>
      </div>
      <div className="flex items-center justify-between gap-3">
        <span className="text-[13px] text-muted-foreground">{tr("Accent")}</span>
        <div className="flex gap-1.5">
          {Object.entries(ACCENTS).map(([v, c]) => (
            <Tooltip key={v} content={tr(ACCENT_NAMES[v])} side="top">
              <button
                type="button"
                aria-label={tr(ACCENT_NAMES[v])}
                aria-pressed={accent === v}
                onClick={() => {
                  setAppearance("accent", v);
                  setAccent(v);
                }}
                className={cn(
                  "size-6 cursor-pointer rounded-full ring-offset-2 ring-offset-popover transition-shadow",
                  accent === v && "ring-2 ring-foreground/60"
                )}
                style={{ background: c }}
              />
            </Tooltip>
          ))}
        </div>
      </div>
      <div className="flex items-center justify-between gap-3">
        <span className="text-[13px] text-muted-foreground">{tr("Text size")}</span>
        <div className={seg}>
          {TEXT_SIZES.map((t2) => (
            <Tooltip key={t2.id} content={tr(t2.label)} side="top">
              <button
                type="button"
                aria-pressed={size === t2.id}
                aria-label={tr(t2.label)}
                className={opt(size === t2.id)}
                onClick={() => setAppearance("text", t2.id)}
              >
                <span style={{ fontSize: { sm: 11, md: 12.5, lg: 14, xl: 15.5 }[t2.id] }}>{"A"}</span>
              </button>
            </Tooltip>
          ))}
        </div>
      </div>
      {fsSupported && (
        <div className="flex items-center justify-between gap-3">
          <span className="text-[13px] text-muted-foreground">{tr("Full screen")}</span>
          <Tooltip content={full ? tr("Exit fullscreen") : tr("Enter fullscreen")} side="top">
            <button
              type="button"
              className={cn(opt(full), "border border-border")}
              onClick={() =>
                void (full ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => undefined)
              }
            >
              {full ? <Minimize2 className="size-3.5" /> : <Maximize2 className="size-3.5" />}
              {full ? tr("Exit") : tr("Enter")}
            </button>
          </Tooltip>
        </div>
      )}
    </div>
  );
}

export function useDismissPopover(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!open) return;
    const onMouseDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose();
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("mousedown", onMouseDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("mousedown", onMouseDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open, onClose]);
  return ref;
}
