export interface ComparisonNoteProps {
  rankText: string; // 例 "全国17位／47"
  averageText: string; // 例 "全国平均（加重平均）：31.4%"
}

/** 全国順位と平均の小さな1行。事実だけ（評価の色・矢印は付けない。D-4/D-6/D-18）。「＋」に畳まず見える所に置く（運営者裁定③） */
export function ComparisonNote({ rankText, averageText }: ComparisonNoteProps) {
  return (
    <p className="ui-cmp">
      <span>{rankText}</span> <span>{averageText}</span>
    </p>
  );
}

export default ComparisonNote;
