"use client";

// components/HomeSearchBox.tsx
// トップページの検索窓。入力を /search#q=… へ渡すだけのクライアント部品。
// 検索語はアドレスの「#」以降に載せる。「#」以降はブラウザから外へ送られないため、配信事業者やアクセス計測に
// 検索語が届かない（launch-backlog.md D-5。「?」以降に載せると通信として配信側に届く）。
// 検索の挙動・結果は app/search/page.tsx が担う（ui-vi §2.1/§2.3）。
// 形と色は UIプロトタイプ（UI-top/home.css。app/ui.css の .ui-search）。

import { useState } from "react";
import { useRouter } from "next/navigation";
import { SearchIcon } from "@/components/ui/Parts";
import { m, type Msgs } from "@/lib/i18n-client";

/** msgs＝lib/i18n-ids.ts の HOME_SEARCH_MSG_IDS をサーバー側で辞書から引いたもの */
export function HomeSearchBox({ msgs }: { msgs: Msgs }) {
  const router = useRouter();
  const [q, setQ] = useState("");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const v = q.trim();
    router.push(v ? `/search#q=${encodeURIComponent(v)}` : "/search");
  };

  return (
    <form onSubmit={submit} role="search" className="ui-search">
      <SearchIcon />
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={m(msgs, "sr-placeholder")} aria-label={m(msgs, "sr-input-label")} />
      <button type="submit">{m(msgs, "home-search-go")}</button>
    </form>
  );
}
