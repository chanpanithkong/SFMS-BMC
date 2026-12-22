"use client";

import { CheckCircle2, XCircle } from "lucide-react";
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { api } from "@/lib/api";
import { applyLive, type LiveEvent } from "@/lib/live-data";

type Listener = (message: LiveEvent) => void;
interface Notice {
  id: number;
  ok: boolean;
  text: string;
}
interface LiveValue {
  connected: boolean;
  /** Increases at each new connection, so pages load the current state again (IF-WS-01) */
  generation: number;
  subscribe: (listener: Listener) => () => void;
  notify: (text: string, ok?: boolean) => void;
}

const LiveContext = createContext<LiveValue | null>(null);
// The server sends at least one message every 2 s, so silence shows a lost connection within 5 s (IF-UI-02)
const SILENCE_MS = 4500;
const RELOAD_GAP_MS = 1000; // at most one request per second and page because of live messages

export function useLive(): LiveValue {
  const value = useContext(LiveContext);
  if (!value) throw new Error("useLive needs LiveProvider");
  return value;
}

export function LiveProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const active = !!user && !user.must_change_password;
  const [connected, setConnected] = useState(true);
  const [generation, setGeneration] = useState(0);
  const [notices, setNotices] = useState<Notice[]>([]);
  const listeners = useRef(new Set<Listener>());

  useEffect(() => {
    if (!active) return;
    let socket: WebSocket | null = null;
    let stopped = false;
    let busy = false;
    let last = Date.now();
    let nextTry = 0;
    let delay = 500;

    const lost = () => {
      setConnected(false);
      const old = socket;
      socket = null;
      old?.close();
      nextTry = Date.now() + delay;
      delay = Math.min(delay * 2, 5000);
    };

    const connect = async () => {
      busy = true;
      try {
        const { ticket } = await api<{ ticket: string }>("/auth/ws-ticket", "POST");
        if (stopped) return;
        const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws?ticket=${ticket}`);
        socket = ws;
        last = Date.now();
        ws.onopen = () => {
          delay = 500;
          last = Date.now();
          setConnected(true);
          setGeneration((g) => g + 1);
        };
        ws.onmessage = (message) => {
          last = Date.now();
          const live = JSON.parse(message.data) as LiveEvent;
          if (live.event !== "ping") listeners.current.forEach((listener) => listener(live));
        };
        ws.onclose = () => {
          if (socket === ws && !stopped) lost();
        };
      } catch {
        if (!stopped) lost();
      } finally {
        busy = false;
      }
    };

    const tick = () => {
      if (socket) {
        if (Date.now() - last > SILENCE_MS) lost();
      } else if (!busy && Date.now() >= nextTry) void connect();
    };
    const offline = () => socket && lost();
    const online = () => {
      nextTry = 0;
      tick();
    };
    tick();
    const timer = window.setInterval(tick, 500);
    window.addEventListener("offline", offline);
    window.addEventListener("online", online);
    return () => {
      stopped = true;
      window.clearInterval(timer);
      window.removeEventListener("offline", offline);
      window.removeEventListener("online", online);
      socket?.close();
      setConnected(true);
    };
  }, [active]);

  const subscribe = useCallback((listener: Listener) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  const notify = useCallback((text: string, ok = true) => {
    const id = Date.now() + Math.random();
    setNotices((all) => [...all.slice(-2), { id, ok, text }]);
    window.setTimeout(() => setNotices((all) => all.filter((n) => n.id !== id)), ok ? 4000 : 8000);
  }, []);

  const value = useMemo(() => ({ connected, generation, subscribe, notify }), [connected, generation, subscribe, notify]);
  return (
    <LiveContext.Provider value={value}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-4 top-20 z-[120] lg:top-auto lg:bottom-6 flex flex-col items-center gap-2">
        {notices.map((n) => (
          <div key={n.id} className="pointer-events-auto rise flex max-w-md items-start gap-2.5 rounded-xl border border-border bg-popover px-4 py-3.5 text-sm font-medium text-popover-foreground shadow-xl">
            {n.ok ? <CheckCircle2 className="mt-px size-5 shrink-0 text-success" /> : <XCircle className="mt-px size-5 shrink-0 text-danger" />}
            <span>{n.text}</span>
          </div>
        ))}
      </div>
    </LiveContext.Provider>
  );
}

/** Load a path and keep it current with matching live events. It loads again only when an event is not enough, and after a new connection. */
export function useApi<T>(path: string | null, events?: string[], everyMs?: number) {
  const { subscribe, generation } = useLive();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const latest = useRef(0);
  const shown = useRef<string | null>(null);
  const current = useRef<T | null>(null);
  const started = useRef(0);
  current.current = data;

  const reload = useCallback(async () => {
    if (!path) return;
    started.current = Date.now();
    const run = ++latest.current;
    try {
      const result = await api<T>(path);
      if (run !== latest.current) return; // a newer request is on its way
      shown.current = path;
      setData(result);
      setError(null);
    } catch (e) {
      if (run === latest.current) setError(e);
    }
  }, [path]);

  useEffect(() => {
    void reload();
  }, [reload, generation]);

  useEffect(() => {
    if (!everyMs) return;
    const timer = window.setInterval(() => void reload(), everyMs);
    return () => window.clearInterval(timer);
  }, [everyMs, reload]);

  const wanted = events?.join(" ") ?? "";
  useEffect(() => {
    if (!wanted) return;
    const prefixes = wanted.split(" ");
    let timer = 0;
    let drawing = 0;
    let waiting: LiveEvent[] = [];
    const draw = () => {
      drawing = 0;
      const messages = waiting;
      waiting = [];
      // Start from the data of this moment: it may have been loaded again since the messages came
      setData((now) =>
        messages.reduce<T | null>((before, message) => {
          const after = before === null ? "reload" : applyLive(before, message);
          return after === "reload" ? before : after;
        }, now),
      );
    };
    const stop = subscribe((message) => {
      if (!prefixes.some((p) => message.event.startsWith(p))) return;
      const base = current.current;
      const result = base === null ? "reload" : applyLive(base, message);
      if (result !== "reload") {
        if (result === base) return;
        waiting.push(message);
        drawing ||= window.setTimeout(draw, 100); // many values at once are drawn together
        return;
      }
      timer ||= window.setTimeout(
        () => {
          timer = 0;
          void reload();
        },
        Math.max(150, started.current + RELOAD_GAP_MS - Date.now()), // several events of one change give one request
      );
    });
    return () => {
      stop();
      window.clearTimeout(timer);
      window.clearTimeout(drawing);
    };
  }, [wanted, subscribe, reload]);

  return { data, error, reload, setData, stale: shown.current !== path };
}
