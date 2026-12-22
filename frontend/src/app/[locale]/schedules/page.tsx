"use client";

import { CalendarClock } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, Load } from "@/components/common";
import { Bubble, PLACES } from "@/components/kit";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader, cn } from "@/components/ui";
import { ACTIONS, DAYS, SCHEDULE_RESULTS } from "@/lib/labels";
import type { Schedule } from "@/lib/types";
import { useFormat } from "@/lib/use-format";

export default function SchedulesPage() {
  const { tr, pick } = useAuth();
  const format = useFormat();
  const schedules = useApi<Schedule[]>("/schedules", ["schedule."], 60000);

  return (
    <>
      <PageHeader
        title={tr("Schedules")}
        subtitle={tr("Read-only list of timed device schedules (GMT+7).")}
        icon={CalendarClock}
      />

      <Load of={schedules}>
        {(list) =>
          list.length ? (
            <div className="grid gap-4 md:grid-cols-2 min-[1500px]:grid-cols-3">
              {[...list]
                .sort((a, b) => a.time_local.localeCompare(b.time_local))
                .map((s) => (
                  <Card key={s.id} className={cn("flex flex-col p-4 sm:p-5", !s.is_enabled && "opacity-70")}>
                    <div className="flex items-start justify-between gap-3">
                      <p className="text-4xl leading-none font-bold tracking-tight tabular-nums">{s.time_local}</p>
                      <Badge tone={s.is_enabled ? "emerald" : "neutral"}>{s.is_enabled ? tr("Enabled") : tr("Disabled")}</Badge>
                    </div>
                    <ul className="mt-3 flex flex-wrap gap-1.5">
                      {DAYS.map((day, i) => {
                        const on = s.days_of_week.includes(i + 1);
                        return (
                          <li key={day} aria-hidden={!on} className={cn("rounded-md px-2 py-0.5 text-xs", on ? "bg-accent font-semibold text-accent-foreground" : "bg-muted text-muted-foreground line-through")}>
                            {tr(day)}
                          </li>
                        );
                      })}
                    </ul>
                    <div className="my-4 flex items-center gap-3">
                      <Bubble icon={PLACES[s.zone.type].icon} tone={PLACES[s.zone.type].tone} />
                      <div className="min-w-0">
                        <p className="break-words font-bold">{pick(s.device)}</p>
                        <p className="text-sm text-muted-foreground">
                          {tr(ACTIONS[s.action] ?? s.action)}
                          {s.duration_sec ? ` · ${format.duration(s.duration_sec)}` : ""} · {pick(s.zone)}
                        </p>
                      </div>
                    </div>
                    <dl className="mt-auto grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-1.5 border-t border-border/70 pt-3 text-sm tabular-nums [&>dt]:text-muted-foreground">
                      <dt>{tr("Next")}</dt>
                      <dd className="font-medium">{s.next.length > 0 ? format.dateTime(s.next[0]) : tr("No upcoming run")}</dd>
                      {s.last && (
                        <>
                          <dt>{tr("Last")}</dt>
                          <dd className="flex flex-wrap items-center gap-2">
                            {format.dateTime(s.last.due)}
                            <Badge tone={s.last.result === "success" ? "emerald" : s.last.result === "skipped" ? "neutral" : "amber"}>{tr(SCHEDULE_RESULTS[s.last.result] ?? s.last.result)}</Badge>
                          </dd>
                        </>
                      )}
                    </dl>
                  </Card>
                ))}
            </div>
          ) : (
            <Card>
              <Empty icon={CalendarClock} text="No schedules yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
