import { PREFECTURES } from "@/lib/prefectures";
import { getPrefAreas } from "@/lib/pref-areas";
import { buildMultiFile } from "@/lib/multi-compare";
import { multiMunis } from "@/lib/compare";

// app/compare/data/[file]/route.ts — 「まちを並べて見る」の県ごとの値（/compare/data/{県コード}.json）。
// ビルドのときに1回だけ作る静的なファイル（force-static・GET だけ・リクエストを読まない）。配信のときにサーバーの処理は動かない
// ＝静的書き出し（output:'export'）のまま。値は各カードと同じ関数から作る（lib/multi-compare.ts）。
// 増えるファイルは、このビルドの県の数（日英それぞれ）。

export const dynamic = "force-static";
export const dynamicParams = false;

export function generateStaticParams() {
  return PREFECTURES.filter((p) => multiMunis(p.prefCode).length > 0).map((p) => ({ file: `${p.prefCode}.json` }));
}

export async function GET(_req: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  const code = file.replace(/\.json$/, "");
  const areas = getPrefAreas(code);
  return Response.json(buildMultiFile(code, areas ? areas.map((a) => ({ name: a.name, codes: a.areaCodes })) : null));
}
