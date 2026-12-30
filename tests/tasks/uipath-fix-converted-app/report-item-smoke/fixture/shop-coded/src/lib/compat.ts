/** VB's `&`: concatenates, with Nothing as "". */
export function concat(...parts: unknown[]): string {
  return parts.map((part) => (part === null || part === undefined ? '' : String(part))).join('');
}
