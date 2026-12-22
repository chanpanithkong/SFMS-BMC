"use client";

import React, { useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip as ChartTooltip, XAxis, YAxis } from "recharts";
import { useAuth } from "@/components/auth-provider";
import { Button, Section } from "@/components/ui";
import { msg } from "@/i18n/key";
import { useFormat } from "@/lib/use-format";

export interface Point {
  ts: string;
  value: number;
  min: number;
  max: number;
}
export interface Mark {
  ts: string;
  label: string;
}

/** Round limits and ticks: steps of 1, 2 or 5, never finer than the shown digits. */
function niceScale(low: number, high: number, digits: number) {
  const raw = Math.max((high - low) / 4, digits === 0 ? 1 : 0.1);
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((n) => n * power).find((n) => n >= raw * 0.999) ?? raw;
  const first = Math.floor(low / step + 1e-9);
  const last = Math.max(first + 1, Math.ceil(high / step - 1e-9));
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toFixed(6)));
}

const HOUR = 3600000;
/** Ticks at round local hours or at local midnight (Phnom Penh is always UTC+7). */
function timeTicks(from: number, to: number) {
  const length = to - from;
  const step = length > 10 * 24 * HOUR ? 5 * 24 * HOUR : length > 48 * HOUR ? 24 * HOUR : 6 * HOUR;
  const out: number[] = [];
  for (let t = Math.ceil((from + 7 * HOUR) / step) * step - 7 * HOUR; t <= to; t += step) out.push(t);
  return out;
}

/** One measurement over time: one line, its target range and a mark for each dose or watering (FR-HYDRO-23, FR-IRR-43). */
export function MetricChart({
  title,
  unit,
  digits,
  points,
  from,
  to,
  gapMs,
  range,
  limit,
  marks = [],
  marksLabel = msg("Doses: {count}"),
}: {
  title: string;
  unit: string;
  digits: number;
  points: Point[];
  from: number;
  to: number;
  gapMs: number;
  range?: [number, number];
  limit?: number;
  marks?: Mark[];
  marksLabel?: string;
}) {
  const { tr } = useAuth();
  const format = useFormat();
  const [table, setTable] = useState(false);

  const data = useMemo(() => {
    const out: { t: number; value: number | null; over: number | null }[] = [];
    for (const p of points) {
      const t = new Date(p.ts).getTime();
      const previous = out[out.length - 1];
      if (previous && t - previous.t > gapMs) out.push({ t: previous.t + 1, value: null, over: null }); // missing data stays visible as a gap
      out.push({ t, value: p.value, over: limit !== undefined && p.max > limit ? p.max : null });
    }
    return out;
  }, [points, gapMs, limit]);
  const over = data.filter((d) => d.over !== null).length;

  const values = points.map((p) => p.value);
  const all = [...values, ...data.flatMap((d) => d.over ?? []), ...(range ?? []), ...(limit === undefined ? [] : [limit])];
  const ticks = niceScale(Math.min(...all), Math.max(...all), digits);
  const days = to - from > 2 * 86400000;
  const summary = points.length
    ? tr("{name}: lowest {min}, highest {max}, last {last} {unit}", {
        name: tr(title),
        min: Math.min(...values).toFixed(digits),
        max: Math.max(...values).toFixed(digits),
        last: values[values.length - 1].toFixed(digits),
        unit,
      })
    : "";

  return (
    <Section
      title={title}
      description={unit}
      actions={
        <Button variant="outline" size="sm" aria-pressed={table} onClick={() => setTable(!table)} disabled={!points.length}>
          {table ? tr("Show chart") : tr("Show table")}
        </Button>
      }
    >
      {!points.length ? (
        <p className="grid h-56 place-items-center text-sm text-muted-foreground">{tr("No data for this period.")}</p>
      ) : table ? (
        <div className="scrollbar-thin h-56 overflow-y-auto" tabIndex={0} role="region" aria-label={tr(title)}>
          <table className="w-full text-sm tabular-nums">
            <thead className="sticky top-0 bg-card text-left text-xs text-muted-foreground">
              <tr>
                <th className="py-1.5">{tr("Time")}</th>
                <th className="text-right">{tr("Average")}</th>
                <th className="text-right">{tr("Lowest")}</th>
                <th className="text-right">{tr("Highest")}</th>
              </tr>
            </thead>
            <tbody>
              {[...points].reverse().map((p) => (
                <tr key={p.ts} className="border-t border-border">
                  <td className="py-1.5">{format.dateTime(p.ts)}</td>
                  <td className="text-right">{p.value.toFixed(digits)}</td>
                  <td className="text-right">{p.min.toFixed(digits)}</td>
                  <td className="text-right">{p.max.toFixed(digits)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <figure>
          <div className="h-56" role="img" aria-label={summary}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} accessibilityLayer={false}>
                <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5" />
                {range && <ReferenceArea y1={range[0]} y2={range[1]} fill="var(--success)" fillOpacity={0.1} />}
                {limit !== undefined && <ReferenceLine y={limit} stroke="var(--muted-foreground)" strokeDasharray="4 4" />}
                {marks.map((m, i) => (
                  <ReferenceLine key={`${m.ts}-${i}`} x={new Date(m.ts).getTime()} stroke="var(--muted-foreground)" strokeWidth={1} strokeDasharray="2 3" />
                ))}
                <XAxis
                  type="number"
                  dataKey="t"
                  domain={[from, to]}
                  scale="time"
                  ticks={timeTicks(from, to)}
                  minTickGap={16}
                  tickFormatter={(t: number) => (days ? format.day(t) : format.time(t))}
                  tick={{ fontSize: 12, fill: "var(--muted-foreground)" }}
                  stroke="var(--border)"
                  tickLine={false}
                />
                <YAxis
                  domain={[ticks[0], ticks[ticks.length - 1]]}
                  ticks={ticks}
                  interval={0}
                  tickFormatter={(v: number) => v.toFixed(digits === 0 ? 0 : 1)}
                  width={40}
                  tick={{ fontSize: 12, fill: "var(--muted-foreground)" }}
                  axisLine={false}
                  tickLine={false}
                />
                <ChartTooltip
                  isAnimationActive={false}
                  cursor={{ stroke: "var(--muted-foreground)", strokeWidth: 1 }}
                  content={({ active, payload }) => {
                    const row = payload?.[0]?.payload as { t: number; value: number | null; over: number | null } | undefined;
                    if (!active || !row || row.value === null) return null;
                    const near = marks.filter((m) => Math.abs(new Date(m.ts).getTime() - row.t) <= gapMs / 2);
                    return (
                      <div className="rounded-xl border border-border bg-popover px-3.5 py-2.5 text-xs text-popover-foreground shadow-lg">
                        <p className="text-muted-foreground">{format.dateTime(row.t)}</p>
                        <p className="text-sm font-semibold tabular-nums">
                          {row.value.toFixed(digits)} {unit}
                        </p>
                        {row.over !== null && <p>{tr("Over the limit, highest {value}", { value: row.over.toFixed(digits) })}</p>}
                        {near.slice(0, 5).map((m, i) => (
                          <p key={i}>
                            {format.time(m.ts)} · {m.label}
                          </p>
                        ))}
                      </div>
                    );
                  }}
                />
                <Line type="linear" dataKey="value" stroke="var(--chart-1)" strokeWidth={2.5} strokeLinecap="round" dot={false} activeDot={{ r: 4, stroke: "var(--card)", strokeWidth: 2 }} isAnimationActive={false} />
                {over > 0 && <Line dataKey="over" stroke="none" dot={{ r: 2.5, fill: "var(--danger)", stroke: "none" }} activeDot={false} isAnimationActive={false} />}
              </LineChart>
            </ResponsiveContainer>
          </div>
          <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
            {range && (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-3 w-4 rounded-sm border border-success/40 bg-success/15" aria-hidden />
                {tr("Target {min} to {max}", { min: range[0], max: range[1] })}
              </span>
            )}
            {limit !== undefined && (
              <span className="inline-flex items-center gap-1.5">
                <span className="w-4 border-t-2 border-dashed border-muted-foreground" aria-hidden />
                {tr("Warning above {limit}", { limit })}
              </span>
            )}
            {over > 0 && (
              <span className="inline-flex items-center gap-1.5">
                <span className="size-2 rounded-full bg-danger" aria-hidden />
                {tr("Over the limit (highest value)")}
              </span>
            )}
            {marks.length > 0 && (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-3 border-l border-dashed border-muted-foreground" aria-hidden />
                {tr(marksLabel, { count: marks.length })}
              </span>
            )}
          </figcaption>
        </figure>
      )}
    </Section>
  );
}
