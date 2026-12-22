import type { Metadata } from "next";
import localFont from "next/font/local";
import { notFound } from "next/navigation";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getMessages } from "next-intl/server";
import React from "react";
import { AppShell } from "@/components/app-shell";
import { AuthProvider } from "@/components/auth-provider";
import { LiveProvider } from "@/components/live";
import { routing } from "@/i18n/routing";
import { ThemePreferencesProvider } from "@/lib/theme-preferences";
import "../globals.css";

const geist = localFont({
  src: [
    { path: "../fonts/geist-latin.woff2", weight: "100 900", style: "normal" },
    { path: "../fonts/geist-latin-ext.woff2", weight: "100 900", style: "normal" },
  ],
  variable: "--font-geist-sans",
  display: "swap",
});

const geistMono = localFont({
  src: [{ path: "../fonts/geist-mono-latin.woff2", weight: "100 900", style: "normal" }],
  variable: "--font-geist-mono",
  display: "swap",
});

const khmer = localFont({
  src: [{ path: "../fonts/noto-sans-khmer.woff2", weight: "100 900", style: "normal" }],
  variable: "--font-khmer",
  display: "swap",
});

export const metadata: Metadata = {
  title: "SHF — Smart Home and Farm",
  description: "Live monitoring for Smart Home, Poultry Farm, Hydroponics and Soil Irrigation.",
  icons: { icon: "/icon-192.png", apple: "/icon-192.png" },
};

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  const messages = await getMessages();

  return (
    <html lang={locale} data-font-scale="xl" className={`${geist.variable} ${geistMono.variable} ${khmer.variable}`} suppressHydrationWarning>
      <body>
        <NextIntlClientProvider messages={messages} locale={locale} timeZone="Asia/Phnom_Penh">
          <ThemePreferencesProvider>
            <AuthProvider>
              <LiveProvider>
                <AppShell>{children}</AppShell>
              </LiveProvider>
            </AuthProvider>
          </ThemePreferencesProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
