"use client";

import { useMemo, useState, type ReactNode } from "react";
import Link from "@/components/SiteLink";
import { Chev, SearchIcon } from "@/components/ui/Parts";
import { normalizeSearchKey } from "@/lib/search-normalize";

// components/PrefMunicipalityPicker.tsx — 県ページの「市町村を選ぶ」（2026-12-14 UI改修・UIプロトタイプに準拠）。
// 地域区分ごとに市町村のリンクを並べ、名前・読みで絞り込める。並びは区分内で団体コード順（呼び出し側で並べて渡す）。
// 区分の順も、区分内の順も、評価の順ではない（D-6）。文言はサーバー側で引いて props で渡す（lib/i18n はクライアントで読まない）。

export interface PickerItem {
  code: string;
  label: string;
  href: string;
  /** 正規化済みの検索キー（名前・読み） */
  keys: string[];
  /** 政令指定都市の区 */
  wards?: { code: string; label: string; href: string }[];
  wardsHeading?: string;
}

export interface PickerArea {
  id: string;
  name: string;
  countLabel: string;
  items: PickerItem[];
}

export function PrefMunicipalityPicker({
  heading,
  totalLabel,
  placeholder,
  noneLabel,
  areas,
  extra,
}: {
  /** 見出しの横に置くもの（「まちを並べて見る」の入口。2026-12-19） */
  extra?: ReactNode;
  heading: string;
  totalLabel: string;
  placeholder: string;
  noneLabel: string;
  areas: PickerArea[];
}) {
  const [q, setQ] = useState("");
  const key = normalizeSearchKey(q);
  const shown = useMemo(
    () =>
      areas
        .map((a) => ({ ...a, items: key === "" ? a.items : a.items.filter((m) => m.keys.some((k) => k.includes(key))) }))
        .filter((a) => a.items.length > 0),
    [areas, key],
  );
  return (
    <section>
      <div className="ui-psub">
        <h2>
          {heading}
          <small>{totalLabel}</small>
        </h2>
        {extra}
        <label className="ui-find">
          <SearchIcon />
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} aria-label={placeholder} />
        </label>
      </div>
      {shown.length === 0 && <p className="ui-nothing" role="status">{noneLabel}</p>}
      {shown.map((a) => (
        <div key={a.id} className="ui-district">
          <div>
            <h3>{a.name}</h3>
            <small>{a.countLabel}</small>
          </div>
          <ul className="ui-towns">
            {a.items.flatMap((m) => [
              <li key={m.code}>
                <Link href={m.href}>{m.label}<Chev /></Link>
              </li>,
              ...(m.wards && m.wards.length > 0 && key === ""
                ? [
                    <li key={`${m.code}-w`} className="ui-wards">
                      <p>{m.wardsHeading}</p>
                      <ul>
                        {m.wards.map((w) => (
                          <li key={w.code}><Link href={w.href}>{w.label}<Chev /></Link></li>
                        ))}
                      </ul>
                    </li>,
                  ]
                : []),
            ])}
          </ul>
        </div>
      ))}
    </section>
  );
}
