"use client";

import { Maximize2, Minimize2 } from "lucide-react";
import React, { useEffect, useState } from "react";
import { BAR_BUTTON } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { cn } from "@/components/ui";

interface FullscreenDoc extends Document {
  webkitFullscreenElement?: Element | null;
  webkitExitFullscreen?: () => Promise<void> | void;
}
interface FullscreenEl extends HTMLElement {
  webkitRequestFullscreen?: () => Promise<void> | void;
}

function isFullscreenNow(): boolean {
  if (typeof document === "undefined") return false;
  const doc = document as FullscreenDoc;
  return Boolean(doc.fullscreenElement || doc.webkitFullscreenElement);
}

export function FullscreenButton() {
  const { tr } = useAuth();
  const [full, setFull] = useState(false);

  useEffect(() => {
    const sync = () => setFull(isFullscreenNow());
    sync();
    document.addEventListener("fullscreenchange", sync);
    document.addEventListener("webkitfullscreenchange", sync);
    return () => {
      document.removeEventListener("fullscreenchange", sync);
      document.removeEventListener("webkitfullscreenchange", sync);
    };
  }, []);

  const toggle = async () => {
    const doc = document as FullscreenDoc;
    const root = document.documentElement as FullscreenEl;
    try {
      if (isFullscreenNow()) {
        if (doc.exitFullscreen) await doc.exitFullscreen();
        else if (doc.webkitExitFullscreen) await doc.webkitExitFullscreen();
      } else {
        if (root.requestFullscreen) await root.requestFullscreen();
        else if (root.webkitRequestFullscreen) await root.webkitRequestFullscreen();
      }
    } catch {
      // ignore permission denial
    }
  };

  return (
    <button
      type="button"
      onClick={() => void toggle()}
      aria-label={tr(full ? "Exit Fullscreen" : "Enter Fullscreen")}
      aria-pressed={full}
      className={cn("hidden sm:flex", BAR_BUTTON)}
    >
      {full ? <Minimize2 className="size-4" /> : <Maximize2 className="size-4" />}
    </button>
  );
}
