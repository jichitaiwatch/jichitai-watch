// lib/fact-cards.ts
//
// 新カード（医療・保育所等・学校・園）の最新値を、長期系列（data/exp_*.json・L-18）から作る。サーバー側（ビルド時）専用。
// 各項目は「その系列で値のある最新の年」を使い、その年を時点として併記する（年は項目ごとに違うため）。値の無い項目は出さない（D-25）。
import { getExpSeries, type ExpPoint } from "@/lib/expansion-series";
import { tf } from "@/lib/i18n";
import type { FactItem } from "@/components/FactGridCard";
import type { DataMeta } from "@/lib/metrics";

const SSDS_URL = "https://www.e-stat.go.jp/regional-statistics/ssdsview/municipality";

function latest(pts: ExpPoint[] | undefined): [number, number] | null {
  if (!pts) return null;
  for (let i = pts.length - 1; i >= 0; i--) if (pts[i][1] !== null) return [pts[i][0], pts[i][1] as number];
  return null;
}

type Spec = { labelId: string; group: string; key: string; unitId: string; dateId: "fc-date-oct1" | "fc-date-dec31" | "fc-date-may1" | "fc-date-apr1" };

function build(areaCode: string, specs: Spec[]): { row: { items: FactItem[] }; meta: DataMeta } | null {
  const items: FactItem[] = [];
  let updated = "";
  for (const sp of specs) {
    const set = getExpSeries(sp.group, areaCode);
    const hit = latest(set?.series[sp.key]);
    if (!set || !hit) continue;
    items.push({ labelId: sp.labelId, value: hit[1], unitId: sp.unitId, when: tf(sp.dateId, { y: String(hit[0]) }) });
    if (set.updated > updated) updated = set.updated;
  }
  if (items.length === 0) return null;
  return { row: { items }, meta: { sourceUrl: SSDS_URL, updated, fetchedAt: updated } };
}

export const getMedicalCard = (areaCode: string) =>
  build(areaCode, [
    { labelId: "tl-hospitals", group: "exp_iryo", key: "hospitals", unitId: "tu-sites", dateId: "fc-date-oct1" },
    { labelId: "tl-clinics", group: "exp_iryo", key: "clinics", unitId: "tu-sites", dateId: "fc-date-oct1" },
    { labelId: "tl-dental", group: "exp_iryo", key: "dental_clinics", unitId: "tu-sites", dateId: "fc-date-oct1" },
    { labelId: "tt-doctors", group: "exp_iryo", key: "doctors", unitId: "tu-persons", dateId: "fc-date-dec31" },
  ]);

export const getNurseryCard = (areaCode: string) =>
  build(areaCode, [
    { labelId: "fc-nursery-count", group: "exp_hoiku", key: "nursery_facilities", unitId: "tu-sites", dateId: "fc-date-oct1" },
    { labelId: "fc-nursery-cap", group: "exp_nursery_capacity", key: "nursery_capacity", unitId: "tu-persons", dateId: "fc-date-apr1" },
  ]);

export const getSchoolCard = (areaCode: string) =>
  build(areaCode, [
    { labelId: "tl-kinder", group: "exp_kyoiku", key: "kindergartens", unitId: "tu-sites", dateId: "fc-date-may1" },
    { labelId: "tl-kinder-children", group: "exp_kyoiku", key: "kindergarten_children", unitId: "tu-persons", dateId: "fc-date-may1" },
    { labelId: "tl-elem", group: "exp_kyoiku", key: "elementary_schools", unitId: "tu-sites", dateId: "fc-date-may1" },
    { labelId: "tl-elem-pupils", group: "exp_kyoiku", key: "elementary_pupils", unitId: "tu-persons", dateId: "fc-date-may1" },
    { labelId: "tl-junior", group: "exp_kyoiku", key: "junior_high_schools", unitId: "tu-sites", dateId: "fc-date-may1" },
    { labelId: "tl-junior-pupils", group: "exp_kyoiku", key: "junior_high_pupils", unitId: "tu-persons", dateId: "fc-date-may1" },
  ]);
