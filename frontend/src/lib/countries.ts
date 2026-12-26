/** Countries named in the reader's language. The server says which ones it has figures for. */
export function countryOptions(codes: string[], language: string) {
  const names = new Intl.DisplayNames(language, { type: "region" });
  return codes.map((code) => ({ code, name: names.of(code) ?? code })).sort((a, b) => a.name.localeCompare(b.name, language));
}

/** Where the visitor most likely is; only a starting point, and always changeable. */
export function guessCountry(codes: string[]): string {
  if (Intl.DateTimeFormat().resolvedOptions().timeZone === "Africa/Cairo") return "EG";
  const region = new Intl.Locale(navigator.language).maximize().region;
  return region && codes.includes(region) ? region : "EG";
}
