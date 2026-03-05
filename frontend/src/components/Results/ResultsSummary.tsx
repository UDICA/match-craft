import { CheckCircle2, HelpCircle, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
} from "@/components/ui/card";
import type { ResultsSummary as ResultsSummaryType } from "@/types";

interface ResultsSummaryProps {
  results: ResultsSummaryType;
}

interface SummaryCardData {
  label: string;
  count: number;
  percentage: string;
  icon: React.ReactNode;
  colorClass: string;
  borderClass: string;
}

/**
 * Three-card summary of matching results: confirmed matches, possible
 * matches needing review, and non-matches. Also displays total pair count
 * and how many pairs have been labeled so far.
 */
export function ResultsSummary({ results }: ResultsSummaryProps) {
  const total_pairs = results.total_pairs ?? 0;
  const match_count = results.match_count ?? 0;
  const non_match_count = results.non_match_count ?? 0;
  const possible_count = results.possible_count ?? 0;
  const labeled_count = results.labeled_count ?? 0;

  const pct = (n: number) =>
    total_pairs > 0 ? ((n / total_pairs) * 100).toFixed(1) + "%" : "0%";

  const cards: SummaryCardData[] = [
    {
      label: "Matches",
      count: match_count,
      percentage: pct(match_count),
      icon: <CheckCircle2 className="size-5" />,
      colorClass: "text-match",
      borderClass: "border-match/30",
    },
    {
      label: "Possible Matches",
      count: possible_count,
      percentage: pct(possible_count),
      icon: <HelpCircle className="size-5" />,
      colorClass: "text-possible",
      borderClass: "border-possible/30",
    },
    {
      label: "Non-Matches",
      count: non_match_count,
      percentage: pct(non_match_count),
      icon: <XCircle className="size-5" />,
      colorClass: "text-nonmatch",
      borderClass: "border-nonmatch/30",
    },
  ];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        {cards.map((card) => (
          <Card key={card.label} className={cn("border", card.borderClass)}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                {card.label}
              </CardTitle>
              <span className={card.colorClass}>{card.icon}</span>
            </CardHeader>
            <CardContent>
              <p className={cn("text-2xl font-bold tabular-nums", card.colorClass)}>
                {card.count.toLocaleString()}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {card.percentage} of all pairs
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="flex gap-6 text-sm text-muted-foreground">
        <span>
          Total pairs: <strong className="text-foreground">{total_pairs.toLocaleString()}</strong>
        </span>
        <span>
          Labeled: <strong className="text-foreground">{labeled_count.toLocaleString()}</strong>
        </span>
        {results.model_trained && (
          <span className="text-match">Model trained</span>
        )}
      </div>
    </div>
  );
}
