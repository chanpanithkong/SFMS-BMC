import { createNavigation } from "next-intl/navigation";
import { defineRouting } from "next-intl/routing";

export const routing = defineRouting({ locales: ["en", "km"], defaultLocale: "en", localePrefix: "always" });
export type Locale = (typeof routing.locales)[number];
export const { Link, usePathname, useRouter } = createNavigation(routing);
