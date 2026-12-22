"use client";

import { Cctv, ImageOff, Loader2, Maximize2, Play, Square, X } from "lucide-react";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Bubble } from "@/components/kit";
import { useApi } from "@/components/live";
import { LiveVideo } from "@/components/live-video";
import { Badge, Button, Card, cn, Modal } from "@/components/ui";
import { picture } from "@/lib/api";
import { CAMERA_REASONS } from "@/lib/labels";
import type { AlertPhoto, Camera } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

/** A picture behind the sign-in. It loads again when `version` changes and keeps the old one until then. */
function usePicture(path: string | null, version?: string | null) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!path) return;
    let gone = false;
    picture(path).then(
      (blob) => {
        if (gone) return;
        setFailed(false);
        setUrl(URL.createObjectURL(blob));
      },
      () => !gone && setFailed(true)
    );
    return () => {
      gone = true;
    };
  }, [path, version]);
  useEffect(() => () => void (url && URL.revokeObjectURL(url)), [url]);
  return { url, failed };
}

export function CameraBadge({ camera }: { camera: Pick<Camera, "online"> }) {
  const { tr } = useAuth();
  if (camera.online === null) return <Badge>{tr("Checking")}</Badge>;
  return <Badge tone={camera.online ? "emerald" : "rose"}>{camera.online ? tr("Connected") : tr("No connection")}</Badge>;
}

/** One camera: a still photo with its time, and live video after a press (FR-CAM-04). */
export function CameraCard({ camera, showZone = true }: { camera: Camera; showZone?: boolean }) {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const [live, setLive] = useState(false);
  const [full, setFull] = useState(false);
  const { url } = usePicture(camera.photo_ts ? `/cameras/${camera.id}/photo` : null, camera.photo_ts);
  const name = pick(camera);
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
        <div className="min-w-0">
          <h3 className="break-words text-base font-bold">{name}</h3>
          {showZone && <p className="text-xs text-muted-foreground">{camera.zone ? pick(camera.zone) : tr("No zone")}</p>}
        </div>
        <CameraBadge camera={camera} />
      </div>
      <div className="relative aspect-video bg-black">
        {live && !full ? (
          <LiveVideo cameraId={camera.id} name={name} className="absolute inset-0" />
        ) : (
          <>
            {url ? (
              // eslint-disable-next-line @next/next/no-img-element -- a picture from memory, not a file of the site
              <img src={url} alt={tr("Photo from {name}", { name })} className={cn("size-full object-contain", !camera.online && "opacity-50 grayscale")} />
            ) : (
              <div className="grid size-full place-items-center text-white/80">
                {camera.online === null ? <Loader2 className="size-7 animate-spin" aria-label={tr("Loading")} /> : <ImageOff className="size-7" aria-hidden />}
              </div>
            )}
            {camera.photo_ts && (
              <p className="absolute bottom-2 left-2 rounded-md bg-black/75 px-2 py-1 text-xs font-medium text-white tabular-nums">
                {camera.online ? tr("Photo, {time}", { time: format.seconds(camera.photo_ts) }) : tr("Old photo, {time}", { time: format.seconds(camera.photo_ts) })}
              </p>
            )}
          </>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2 px-4 py-3">
        {live ? (
          <Button variant="outline" size="lg" onClick={() => setLive(false)}>
            <Square className="size-4" />
            {tr("Stop")}
          </Button>
        ) : (
          <Button size="lg" onClick={() => setLive(true)}>
            <Play className="size-4" />
            {tr("Watch live")}
          </Button>
        )}
        <Button variant="outline" size="lg" onClick={() => setFull(true)}>
          <Maximize2 className="size-4" />
          {tr("Full screen")}
        </Button>
        {camera.online === false && camera.reason && <p className="basis-full text-sm text-danger">{tr(CAMERA_REASONS[camera.reason] ?? camera.reason)}</p>}
      </div>
      {full && <FullScreen camera={camera} onClose={() => setFull(false)} />}
    </Card>
  );
}

/** The large stream over the whole screen (FR-CAM-03). Phones without this browser function still get the whole page. */
function FullScreen({ camera, onClose }: { camera: Camera; onClose: () => void }) {
  const { tr, pick } = useAuth();
  const box = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const element = box.current;
    const before = document.activeElement as HTMLElement | null;
    let real = false;
    element?.querySelector("button")?.focus();
    element?.requestFullscreen?.().then(
      () => (real = true),
      () => undefined
    );
    const changed = () => real && !document.fullscreenElement && close.current();
    const key = (e: KeyboardEvent) => e.key === "Escape" && close.current();
    document.addEventListener("fullscreenchange", changed);
    window.addEventListener("keydown", key);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("fullscreenchange", changed);
      window.removeEventListener("keydown", key);
      document.body.style.overflow = "";
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
      before?.focus();
    };
  }, []);
  return (
    <div ref={box} role="dialog" aria-modal="true" aria-label={pick(camera)} className="fixed inset-0 z-[110] flex flex-col bg-black text-white">
      <div className="flex items-center justify-between gap-3 px-4 py-2">
        <p className="min-w-0 break-words text-sm font-semibold">{pick(camera)}</p>
        <button type="button" onClick={onClose} aria-label={tr("Close (Esc)")} className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-lg bg-white/15 hover:bg-white/25">
          <X className="size-5" />
        </button>
      </div>
      <LiveVideo cameraId={camera.id} name={pick(camera)} large className="min-h-0 flex-1" />
    </div>
  );
}

/** The cameras of one zone, on the page of that zone. Shows nothing when it has none. */
export function ZoneCameras({ zoneId, className }: { zoneId: string; className?: string }) {
  const { tr } = useAuth();
  const { data } = useApi<Camera[]>(`/cameras?zone_id=${zoneId}`, ["camera."], 60000);
  if (!data?.length) return null;
  return (
    <section className={className}>
      <h2 className="mb-3 flex items-center gap-3 text-lg font-bold tracking-tight">
        <Bubble icon={Cctv} size="sm" />
        {tr("Cameras")}
      </h2>
      <div className="grid items-start gap-4 md:grid-cols-2">
        {data.map((c) => (
          <CameraCard key={c.id} camera={c} showZone={false} />
        ))}
      </div>
    </section>
  );
}

/** Photos taken when the alert started, or the note that there is none (FR-CAM-09, FR-CAM-11). */
export function AlertPhotos({ photos }: { photos: AlertPhoto[] }) {
  const { tr, pick } = useAuth();
  if (!photos.length) return null;
  return (
    <div className="space-y-1.5 pt-1">
      <div className="flex flex-wrap gap-2 empty:hidden">{photos.map((p) => p.id && <Thumbnail key={p.id} photo={p} />)}</div>
      {photos.map(
        (p, i) =>
          !p.id && (
            <p key={i} className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <ImageOff className="size-3.5 shrink-0" aria-hidden />
              {p.expired ? tr("The photo from {name} is no longer kept", { name: pick(p) }) : tr("No photo available from {name}", { name: pick(p) })}
            </p>
          )
      )}
    </div>
  );
}

function Thumbnail({ photo }: { photo: AlertPhoto }) {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const [open, setOpen] = useState(false);
  const { url, failed } = usePicture(`/camera-photos/${photo.id}`);
  const text = `${pick(photo)} · ${format.seconds(photo.ts)}`;
  return (
    <>
      <button type="button" disabled={!url} onClick={() => setOpen(true)} aria-label={tr("Open photo: {name}", { name: text })} className="w-40 cursor-pointer overflow-hidden rounded-lg border border-border text-left">
        <span className="grid aspect-video place-items-center bg-black text-white/80">
          {url ? (
            // eslint-disable-next-line @next/next/no-img-element -- a picture from memory, not a file of the site
            <img src={url} alt={tr("Photo from {name}", { name: pick(photo) })} className="size-full object-contain" />
          ) : failed ? (
            <ImageOff className="size-5" aria-hidden />
          ) : (
            <Loader2 className="size-5 animate-spin" aria-hidden />
          )}
        </span>
        <span className="block px-2 py-1 text-xs text-muted-foreground">{text}</span>
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title={text} maxWidth="max-w-5xl">
        {/* eslint-disable-next-line @next/next/no-img-element -- a picture from memory, not a file of the site */}
        {url && <img src={url} alt={tr("Photo from {name}", { name: pick(photo) })} className="w-full rounded-lg" />}
      </Modal>
    </>
  );
}
