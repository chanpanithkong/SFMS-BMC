"use client";

import { Cctv } from "lucide-react";
import { CameraCard } from "@/components/cameras";
import { Empty, Load } from "@/components/common";
import { useApi } from "@/components/live";
import { PageHeader } from "@/components/ui";
import type { Camera } from "@/lib/types";

export default function CamerasPage() {
  const cameras = useApi<Camera[]>("/cameras", ["camera."], 60000);
  return (
    <>
      <PageHeader title="Cameras" subtitle="Each picture is a photo from the last minute. Press Watch live for video. It stops after 10 minutes and is not recorded." icon={Cctv} />
      <Load of={cameras}>
        {(all) =>
          all.length ? (
            <div className="grid items-start gap-4 md:grid-cols-2 2xl:grid-cols-3">
              {all.map((c) => (
                <CameraCard key={c.id} camera={c} />
              ))}
            </div>
          ) : (
            <Empty text="There are no cameras yet. An admin can add them under Administration, Cameras." icon={Cctv} />
          )
        }
      </Load>
    </>
  );
}
