"use client";

import { Trash2, Upload } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Load, useAction } from "@/components/common";
import { type useApi, useLive } from "@/components/live";
import { Button, Card } from "@/components/ui";
import { api } from "@/lib/api";
import { NODE_TYPES } from "@/lib/labels";
import { useFormat } from "@/lib/use-format";

export interface Firmware {
  node_type: string;
  version: string;
  size: number;
  uploaded_at: string;
}

/** True when `next` is higher than `now`. An unknown running version counts as older; the node decides in the end. */
export function newer(next: string, now: string | undefined): boolean {
  if (!/^\d+\.\d+\.\d+$/.test(now ?? "")) return true;
  const a = next.split(".").map(Number);
  const b = now!.split(".").map(Number);
  const i = a.findIndex((n, k) => n !== b[k]);
  return i >= 0 && a[i] > b[i];
}

/** Stored firmware files, one for each type of node (FR-ADMIN-13). */
export function FirmwareCard({ firmware }: { firmware: ReturnType<typeof useApi<Firmware[]>> }) {
  const { tr } = useAuth();
  const { connected } = useLive();
  const format = useFormat();
  const { busy, run } = useAction();
  const input = React.useRef<HTMLInputElement>(null);
  const choose = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // the same file can be chosen again
    if (file && (await run(() => api("/admin/firmware", "POST", file), tr("Firmware stored. Install it on each device.")))) void firmware.reload();
  };
  return (
    <Card className="mt-6 p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 max-w-prose">
          <h2 className="text-base font-semibold">{tr("Firmware files")}</h2>
          <p className="text-sm text-muted-foreground">{tr("Upload the signed file of a device type. Each device checks the signature and returns to its old version if the new one does not work.")}</p>
        </div>
        <input ref={input} type="file" accept=".bin" className="hidden" onChange={choose} aria-label={tr("Upload firmware")} />
        <Button variant="outline" size="lg" disabled={busy || !connected} onClick={() => input.current?.click()}>
          <Upload className="size-4" />
          {tr("Upload firmware")}
        </Button>
      </div>
      <Load of={firmware}>
        {(files) =>
          files.length ? (
            <ul className="mt-4 divide-y divide-border text-sm">
              {files.map((f) => (
                <li key={f.node_type} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2">
                  <span className="font-medium">
                    {tr(NODE_TYPES[f.node_type] ?? f.node_type)} {f.version}
                  </span>
                  <span className="flex items-center gap-3 text-muted-foreground">
                    {tr("Uploaded {time}", { time: format.seconds(f.uploaded_at) })}
                    <Button
                      variant="outline"
                      size="lg"
                      disabled={busy || !connected}
                      aria-label={tr("Remove firmware {version}", { version: f.version })}
                      onClick={async () => {
                        if (await run(() => api(`/admin/firmware/${f.node_type}`, "DELETE"), tr("Firmware file removed."))) void firmware.reload();
                      }}
                    >
                      <Trash2 className="size-4" />
                    </Button>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-muted-foreground">{tr("No firmware file yet.")}</p>
          )
        }
      </Load>
    </Card>
  );
}
