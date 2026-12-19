import { enDate } from "@/lib/format-en";
import { LOCALE } from "@/lib/locale";

/** "2026-05-08" → "2026年5月8日"。形式が違う値は推測せずそのまま返す */
export function ymd(s: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  if (m && LOCALE === "en") return enDate(s);
  return m ? `${m[1]}年${Number(m[2])}月${Number(m[3])}日` : s;
}
