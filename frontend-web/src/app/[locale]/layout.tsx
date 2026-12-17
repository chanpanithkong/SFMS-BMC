import type { Metadata, Viewport } from "next";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { setRequestLocale } from "next-intl/server";
import localFont from "next/font/local";
import { notFound } from "next/navigation";
import { AppShell } from "@/components/app-shell";
import { AuthProvider } from "@/components/auth-provider";
import { LiveProvider } from "@/components/live";
import { routing } from "@/i18n/routing";
import "../globals.css";

const geistSans = localFont({
  src: [{ path: "../fonts/geist-latin.woff2", weight: "100 900" }],
  variable: "--font-geist-sans",
  display: "swap",
  fallback: ["ui-sans-serif", "system-ui", "sans-serif"],
});

const geistMono = localFont({
  src: [{ path: "../fonts/geist-mono-latin.woff2", weight: "100 900" }],
  variable: "--font-geist-mono",
  display: "swap",
  preload: false,
  fallback: ["ui-monospace", "monospace"],
});

// Self-hosted, so Khmer also displays without Internet access (FR-I18N-06)
const khmer = localFont({
  src: [{ path: "../fonts/noto-sans-khmer.woff2", weight: "100 900" }],
  variable: "--font-khmer",
  display: "swap",
  fallback: ["sans-serif"],
  declarations: [{ prop: "unicode-range", value: "U+1780-17FF, U+19E0-19FF, U+200B-200D, U+25CC" }],
});

export const metadata: Metadata = {
  title: "SHF · Smart Home and Farm",
  description: "Smart Home and Farm (SHF-SRS-001)",
  icons: { icon: "/icon-192.png", apple: "/icon-192.png" },
  appleWebApp: { capable: true, title: "SHF" },
};
export const viewport: Viewport = { themeColor: "#00694d", width: "device-width", initialScale: 1 };

const themeScript = `try{var d=document.documentElement.dataset,g=function(k){return localStorage.getItem("app."+k)};if(g("theme"))d.theme=g("theme");if(g("accent"))d.accent=g("accent");if(g("text")&&g("text")!=="md")d.text=g("text")}catch(e){}`;

export const generateStaticParams = () => routing.locales.map((locale) => ({ locale }));

export default async function LocaleLayout({ children, params }: { children: React.ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  return (
    <html lang={locale} className={`${geistSans.variable} ${geistMono.variable} ${khmer.variable} antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="font-sans">
        <NextIntlClientProvider>
          <AuthProvider>
            <LiveProvider>
              <AppShell>{children}</AppShell>
            </LiveProvider>
          </AuthProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
