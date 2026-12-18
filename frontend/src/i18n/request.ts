import { hasLocale } from "next-intl";
import { getRequestConfig } from "next-intl/server";
import km from "@/messages/km.json";
import { messageKey } from "./key";
import { routing } from "./routing";

export default getRequestConfig(async ({ requestLocale }) => {
  const requested = await requestLocale;
  const locale = hasLocale(routing.locales, requested) ? requested : routing.defaultLocale;
  const messages = Object.fromEntries(Object.entries(km).map(([en, khmer]) => [messageKey(en), locale === "km" ? khmer : en]));
  return { locale, messages, timeZone: "Asia/Phnom_Penh" };
});
