"use client";

import { Maximize2, Minimize2 } from "lucide-react";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";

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
      className="flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl border border-zinc-200 bg-white px-2.5 text-zinc-700 shadow-sm transition-colors hover:bg-zinc-50"
    >
      {full ? <Minimize2 className="size-4 text-primary" /> : <Maximize2 className="size-4" />}
    </button>
  );
}
