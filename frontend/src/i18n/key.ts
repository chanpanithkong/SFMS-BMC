/** next-intl reads "." in a key as a path, so it is replaced. */
export const messageKey = (text: string) => text.replaceAll(".", "_");
/** Marks English text that is translated later with tr(), so that the check script finds it. */
export const msg = (text: string) => text;
