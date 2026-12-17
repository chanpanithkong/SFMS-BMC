"use client";

import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import React, { createContext, Suspense, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { messageKey } from "@/i18n/key";
import { type Locale, usePathname, useRouter } from "@/i18n/routing";
import { api, ApiError, refreshSession, type Session, setSessionListener, startSession, type User } from "@/lib/api";

type Values = Record<string, string | number>;

interface AuthValue {
  user: User | null;
  /** "loading" until the first refresh has answered; "unreachable" when the server did not answer */
  status: "loading" | "ready" | "unreachable";
  retry: () => void;
  logout: () => Promise<void>;
  can: (capability: string) => boolean;
  lang: Locale;
  setLang: (lang: Locale) => void;
  /** Translate English source text */
  tr: (text: string, values?: Values) => string;
  /** Pick the name_en or name_km style field of a record (FR-I18N-04) */
  pick: (row: object | null | undefined, field?: string) => string;
  errorText: (error: unknown) => string;
}

const AuthContext = createContext<AuthValue | null>(null);
// Kept outside React, so a language change (which loads a new layout) does not sign in again
let current: User | null = null;

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth needs AuthProvider");
  return value;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  return (
    <Suspense>
      <Provider>{children}</Provider>
    </Suspense>
  );
}

function Provider({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  const lang = useLocale() as Locale;
  const router = useRouter();
  const pathname = usePathname();
  const query = useSearchParams().toString();
  const [user, setUser] = useState<User | null>(current);
  const [status, setStatus] = useState<AuthValue["status"]>(current ? "ready" : "loading");

  const load = useCallback(() => {
    refreshSession()
      .then(() => setStatus("ready"))
      .catch((e) => setStatus(e instanceof ApiError && e.status === 401 ? "ready" : "unreachable"));
  }, []);

  useEffect(() => {
    setSessionListener((session: Session | null) => {
      current = session?.user ?? null;
      setUser(current);
      setStatus("ready");
    });
    if (!current) load();
  }, [load]);

  const tr = useCallback(
    (text: string, values?: Values) => {
      const key = messageKey(text);
      return key && t.has(key) ? t(key, values) : text;
    },
    [t]
  );

  const pick = useCallback(
    (row: object | null | undefined, field = "name") => {
      const r = (row ?? {}) as Record<string, string | null | undefined>;
      const [first, second] = lang === "km" ? ["km", "en"] : ["en", "km"];
      return r[`${field}_${first}`] || r[`${field}_${second}`] || "";
    },
    [lang]
  );

  const setLang = useCallback(
    (next: Locale) => {
      router.replace(query ? `${pathname}?${query}` : pathname, { locale: next });
      if (current) {
        current = { ...current, preferred_lang: next };
        api("/me", "PATCH", { preferred_lang: next }).catch(() => undefined); // the page already shows the new language
      }
    },
    [router, pathname, query]
  );

  const value = useMemo<AuthValue>(
    () => ({
      user,
      status,
      retry: () => {
        setStatus("loading");
        load();
      },
      logout: async () => {
        await api("/auth/logout", "POST").catch(() => undefined);
        startSession(null);
      },
      can: (capability) => !!user?.capabilities.includes(capability),
      lang,
      setLang,
      tr,
      pick,
      errorText: (error) =>
        error instanceof ApiError ? (lang === "km" ? error.message_km : error.message_en) : tr("Something went wrong. Reload the page."),
    }),
    [user, status, load, lang, setLang, tr, pick]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
