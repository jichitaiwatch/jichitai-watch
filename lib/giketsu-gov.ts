// 議案と議決のページの「どの団体か」の解決（市区町村 ∪ 県庁）。県議会は県庁のスラッグ（/{pref}/{gov}/gikai/giketsu）に置く。
// 団体コードは area_code で引く（D-17）。県は PrefectureConfig.areaCode（データのある県だけ）。
import { MUNICIPALITIES, getMunicipalityBySlug, type MunicipalityConfig } from "@/lib/municipalities";
import { PREFECTURES, getPrefectureByGovSlug } from "@/lib/prefectures";
import { prefLabel } from "@/lib/place-names";
import { hasGiketsu } from "@/lib/giketsu";
import { t, tf } from "@/lib/i18n";

export type GiketsuGov = {
  /** 画面に出す名前（市区町村名・県名） */
  label: string;
  areaCode: string;
  prefSlug: string;
  /** {gov} のスラッグ */
  slug: string;
  isPref: boolean;
  /** 市区町村のとき、その設定（ページの頭のタブを決める）。県は無し */
  muni?: MunicipalityConfig;
  /** 県庁の入口までのパンくず（日本→県→［県庁］→団体） */
  crumbs: { label: string; href: string }[];
};

export function giketsuGov(pref: string, gov: string): GiketsuGov | null {
  const p = getPrefectureByGovSlug(gov);
  if (p) {
    if (!p.areaCode || !hasGiketsu(p.areaCode)) return null;
    const name = prefLabel(p.prefectureName);
    return {
      label: name, areaCode: p.areaCode, prefSlug: p.prefSlug, slug: p.govSlug, isPref: true,
      crumbs: [
        { label: t("crumb-top"), href: "/" },
        { label: name, href: `/${p.prefSlug}` },
        { label: tf("p-pref-gov", { pref: name }), href: `/${p.prefSlug}/${p.govSlug}` },
      ],
    };
  }
  const m = getMunicipalityBySlug(gov, pref);
  if (!m || !hasGiketsu(m.areaCode)) return null;
  return {
    label: m.label, areaCode: m.areaCode, prefSlug: m.prefSlug, slug: m.slug, isPref: false, muni: m,
    crumbs: [
      { label: t("crumb-top"), href: "/" },
      { label: m.prefectureLabel, href: `/${m.prefSlug}` },
      { label: m.label, href: `/${m.prefSlug}/${m.slug}` },
    ],
  };
}

/** 静的書き出しの対象（議案データのある市区町村と県） */
export function giketsuGovs(): GiketsuGov[] {
  const out: GiketsuGov[] = [];
  for (const m of MUNICIPALITIES) { const g = giketsuGov(m.prefSlug, m.slug); if (g) out.push(g); }
  for (const p of PREFECTURES) { const g = giketsuGov(p.prefSlug, p.govSlug); if (g) out.push(g); }
  return out;
}
