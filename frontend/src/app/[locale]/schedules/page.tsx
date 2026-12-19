"use client";

import { CalendarClock } from "lucide-react";
import React from "react";
import { useAuth } from "@/components/auth-provider";
import { BarMetricChart } from "@/components/charts";
import { Empty, Load } from "@/components/common";
import { useApi } from "@/components/live";
import { Badge, Card, PageHeader } from "@/components/ui";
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
            <div className="space-y-4">
              <BarMetricChart
                title="Enabled schedules by day"
                data={DAYS.map((day, idx) => ({
                  label: tr(day),
                  value: list.filter((s) => s.is_enabled && s.days_of_week.includes(idx + 1)).length,
                  color: "#004e3b",
                }))}
              />
              <div className="space-y-3">
              {list.map((s) => (
                <Card key={s.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold">
                        {pick(s.device)} <span className="font-normal text-muted-foreground">· {pick(s.zone)}</span>
                      </p>
                      <p className="mt-0.5 text-sm text-muted-foreground tabular-nums">
                        {tr(ACTIONS[s.action] ?? s.action)} · <span className="font-medium text-foreground">{s.time_local}</span>
                        {s.duration_sec ? ` · ${format.duration(s.duration_sec)}` : ""}
                      </p>
                    </div>
                    <Badge tone={s.is_enabled ? "emerald" : "neutral"}>
                      {s.is_enabled ? tr("Enabled") : tr("Disabled")}
                    </Badge>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {s.days_of_week.map((d) => (
                      <Badge key={d} tone="neutral">
                        {tr(DAYS[d - 1] ?? String(d))}
                      </Badge>
                    ))}
                  </div>

                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5 text-xs text-muted-foreground">
                    <div>
                      {s.next.length > 0 ? (
                        <span>
                          {tr("Next")}: <span className="text-foreground tabular-nums">{format.dateTime(s.next[0])}</span>
                        </span>
                      ) : (
                        <span>{tr("No upcoming run")}</span>
                      )}
                    </div>
                    {s.last && (
                      <div className="flex items-center gap-1.5 tabular-nums">
                        <span>{tr("Last")}:</span>
                        <Badge tone={s.last.result === "success" ? "emerald" : s.last.result === "skipped" ? "neutral" : "amber"}>
                          {tr(SCHEDULE_RESULTS[s.last.result] ?? s.last.result)}
                        </Badge>
                        <span>{format.dateTime(s.last.due)}</span>
                      </div>
                    )}
                  </div>
                </Card>
              ))}
              </div>
            </div>
          ) : (
            <Card>
              <Empty text="No schedules yet." />
            </Card>
          )
        }
      </Load>
    </>
  );
}
