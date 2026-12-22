"use client";

import type { LucideIcon } from "lucide-react";
import React, { useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/components/auth-provider";
import { Button, Section, cn } from "@/components/ui";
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
export interface BarDatum {
  label: string;
  value: number;
  max?: number;
  color?: string;
  detail?: string;
}

function niceScale(low: number, high: number, digits: number) {
  const raw = Math.max((high - low) / 4, digits === 0 ? 1 : 0.1);
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((n) => n * power).find((n) => n >= raw * 0.999) ?? raw;
  const first = Math.floor(low / step + 1e-9);
  const last = Math.max(first + 1, Math.ceil(high / step - 1e-9));
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toFixed(6)));
}

const HOUR = 3600000;
function timeTicks(from: number, to: number) {
  const length = to - from;
  const step = length > 10 * 24 * HOUR ? 5 * 24 * HOUR : length > 48 * HOUR ? 24 * HOUR : 6 * HOUR;
  const out: number[] = [];
  for (let t = Math.ceil((from + 7 * HOUR) / step) * step - 7 * HOUR; t <= to; t += step) out.push(t);
  return out;
}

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
      if (previous && t - previous.t > gapMs) out.push({ t: previous.t + 1, value: null, over: null });
      out.push({ t, value: p.value, over: limit !== undefined && p.max > limit ? p.max : null });
    }
    return out;
  }, [points, gapMs, limit]);

  const over = data.filter((d) => d.over !== null).length;
  const values = points.map((p) => p.value);
  const all = [...values, ...data.flatMap((d) => d.over ?? []), ...(range ?? []), ...(limit === undefined ? [] : [limit])];
  const ticks = all.length ? niceScale(Math.min(...all), Math.max(...all), digits) : [0, 1];
  const days = to - from > 2 * 86400000;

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
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} accessibilityLayer={false}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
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
                      <div className="rounded-lg border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-lg">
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
                <Line type="linear" dataKey="value" stroke="var(--chart-1)" strokeWidth={2.5} dot={false} activeDot={{ r: 4, stroke: "var(--card)", strokeWidth: 2 }} isAnimationActive={false} />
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

/** A few amounts next to each other. Every bar has its number in words, so it needs no table. */
export function Bars({ title, icon, data, limit, note }: { title: string; icon?: LucideIcon; data: BarDatum[]; limit?: number; note?: string }) {
  const { tr } = useAuth();
  return (
    <Section title={title} icon={icon}>
      <ul className="space-y-3.5">
        {data.map((d) => {
          const full = d.max ?? limit ?? Math.max(1, ...data.map((x) => x.value));
          return (
            <li key={d.label}>
              <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0 break-words font-medium">{d.label}</span>
                <span className="shrink-0 font-semibold tabular-nums">{d.detail ?? d.value}</span>
              </div>
              <div aria-hidden className="h-2.5 overflow-hidden rounded-full bg-foreground/[0.08]">
                <div className={cn("h-full rounded-full transition-[width] duration-500", d.color ?? "bg-primary")} style={{ width: `${full ? Math.min(100, (d.value / full) * 100) : 0}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
      {note && <p className="mt-4 text-xs text-muted-foreground">{note}</p>}
    </Section>
  );
}
