/**
 * Lightweight class name joiner for the Shelter module (no extra dependencies).
 */
export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}
