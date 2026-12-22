"use client";

import { Loader2, Play } from "lucide-react";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Button, cn } from "@/components/ui";
import { msg } from "@/i18n/key";
import { api } from "@/lib/api";
import { CAMERA_REASONS, VIEW_ENDS } from "@/lib/labels";

type State = { kind: "connecting" | "live" | "stalled" } | { kind: "ended"; text: string };

const SILENT_MS = 10000; // FR-CAM-07
const BEHIND_SEC = 2.5; // jump forward when the picture falls further behind (NFR-PERF-07)
const KEEP_SEC = 20;

declare global {
  interface Window {
    ManagedMediaSource?: typeof MediaSource; // Safari on iPhone
  }
}

/** Live video of one camera. It starts at once, so show it only after the person asked for it (FR-CAM-04). */
export function LiveVideo({ cameraId, name, large = false, className }: { cameraId: string; name: string; large?: boolean; className?: string }) {
  const { tr, errorText } = useAuth();
  const video = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<State>({ kind: "connecting" });
  const [run, setRun] = useState(0);
  const texts = useRef({ tr, errorText });
  texts.current = { tr, errorText };

  useEffect(() => {
    const player = video.current;
    if (!player) return;
    let socket: WebSocket | null = null;
    let buffer: SourceBuffer | null = null;
    let closed = false;
    let moved = Date.now();
    let position = -1;
    let url = "";
    const waiting: ArrayBuffer[] = [];

    const stop = () => {
      closed = true;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", hidden);
      socket?.close();
      if (url) URL.revokeObjectURL(url);
    };
    const end = (text: string) => {
      if (closed) return;
      stop();
      setState({ kind: "ended", text });
    };
    const hidden = () => document.hidden && end(msg("The live view stopped because the page was hidden."));
    const timer = window.setInterval(() => {
      if (player.currentTime !== position) {
        position = player.currentTime;
        moved = Date.now();
        if (position > 0) setState((s) => (s.kind === "live" ? s : { kind: "live" }));
      } else if (position > 0 && Date.now() - moved > SILENT_MS) setState((s) => (s.kind === "stalled" ? s : { kind: "stalled" }));
    }, 500);
    document.addEventListener("visibilitychange", hidden);

    const feed = () => {
      if (closed || !buffer || buffer.updating) return;
      try {
        const ranges = buffer.buffered;
        if (ranges.length) {
          const edge = ranges.end(ranges.length - 1);
          if (edge - player.currentTime > BEHIND_SEC) player.currentTime = Math.max(ranges.start(ranges.length - 1), edge - 0.5);
          if (player.currentTime - ranges.start(0) > KEEP_SEC * 2) return buffer.remove(0, player.currentTime - KEEP_SEC);
        }
        const next = waiting.shift();
        if (next) buffer.appendBuffer(next);
      } catch {
        end(msg("The video could not be shown. Try again."));
      }
    };

    const Source = window.ManagedMediaSource ?? window.MediaSource;
    if (!Source) return end(msg("This browser cannot show live video. Update it or use another one."));
    const source = new Source();
    const open = async () => {
      try {
        const { ticket } = await api<{ ticket: string }>(`/cameras/${cameraId}/live`, "POST", { large });
        if (closed) return;
        socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/camera-live?ticket=${ticket}`);
        socket.binaryType = "arraybuffer";
        socket.onmessage = ({ data }) => {
          if (closed) return;
          if (typeof data === "string") {
            const format = (JSON.parse(data) as { value: string }).value;
            if (!Source.isTypeSupported(format)) return end(CAMERA_REASONS.format);
            buffer = source.addSourceBuffer(format);
            buffer.mode = "segments";
            buffer.addEventListener("updateend", feed);
            player.play().catch(() => undefined);
          } else {
            waiting.push(data);
            feed();
          }
        };
        socket.onclose = (e) => end(e.code === 4502 ? (CAMERA_REASONS[e.reason] ?? VIEW_ENDS[4408]) : (VIEW_ENDS[e.code] ?? VIEW_ENDS[4408]));
      } catch (e) {
        end(texts.current.errorText(e));
      }
    };
    source.addEventListener("sourceopen", () => void open(), { once: true });
    player.disableRemotePlayback = true; // needed by ManagedMediaSource
    url = URL.createObjectURL(source);
    player.src = url;
    return stop;
  }, [cameraId, large, run]);

  return (
    <div className={cn("relative bg-black text-white", className)}>
      {/* There is no sound track, so there is nothing to caption (FR-CAM-08) */}
      <video ref={video} muted autoPlay playsInline aria-label={tr("Live video of {name}", { name })} className="size-full object-contain" />
      <p
        role="status"
        className={cn(
          "absolute bottom-2 left-2 z-10 rounded-full px-2.5 py-1 text-xs font-semibold",
          state.kind === "live" ? "bg-red-700" : "bg-black/75"
        )}
      >
        {state.kind === "live" ? tr("Live") : state.kind === "connecting" ? tr("Connecting") : tr("Not live")}
      </p>
      {state.kind !== "live" && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-black/60 p-4 text-center text-sm font-medium">
          {state.kind === "connecting" && <Loader2 className="size-7 animate-spin" aria-hidden />}
          {state.kind === "stalled" && <p>{tr("No new picture for 10 seconds. What you see is old.")}</p>}
          {state.kind === "ended" && (
            <>
              <p>{tr(state.text)}</p>
              <Button
                size="lg"
                onClick={() => {
                  setState({ kind: "connecting" });
                  setRun((n) => n + 1);
                }}
              >
                <Play className="size-4" />
                {tr("Continue")}
              </Button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
