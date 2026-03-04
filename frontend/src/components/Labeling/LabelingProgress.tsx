import { CheckCircle2, XCircle, SkipForward } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

interface LabelingProgressProps {
  /** Total pairs in the labeling set. */
  total: number;
  /** Number of pairs labeled so far (matches + nonMatches). */
  labeled: number;
  /** Pairs labeled as matching. */
  matches: number;
  /** Pairs labeled as non-matching. */
  nonMatches: number;
}

/**
 * Compact progress indicator for the labeling workflow. Shows a progress
 * bar, the count of labeled vs total pairs, and a breakdown by label type.
 */
export function LabelingProgress({
  total,
  labeled,
  matches,
  nonMatches,
}: LabelingProgressProps) {
  const skipped = total > 0 ? Math.max(0, total - labeled - (total - labeled)) : 0;
  const percentage = total > 0 ? (labeled / total) * 100 : 0;
  const remaining = Math.max(0, total - labeled);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium">
          Labeled{" "}
          <span className="tabular-nums">{labeled}</span> of{" "}
          <span className="tabular-nums">{total}</span> pairs
        </span>
        {remaining > 0 && (
          <span className="text-muted-foreground">
            {remaining} remaining
          </span>
        )}
      </div>

      <Progress value={percentage} />

      <div className="flex gap-4 text-xs">
        <div className="flex items-center gap-1.5">
          <CheckCircle2
            className={cn(
              "size-3.5",
              matches > 0 ? "text-green-600" : "text-muted-foreground/50"
            )}
          />
          <span
            className={cn(
              "tabular-nums",
              matches > 0 ? "text-foreground" : "text-muted-foreground"
            )}
          >
            {matches}
          </span>
          <span className="text-muted-foreground">
            {matches === 1 ? "match" : "matches"}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <XCircle
            className={cn(
              "size-3.5",
              nonMatches > 0 ? "text-red-500" : "text-muted-foreground/50"
            )}
          />
          <span
            className={cn(
              "tabular-nums",
              nonMatches > 0 ? "text-foreground" : "text-muted-foreground"
            )}
          >
            {nonMatches}
          </span>
          <span className="text-muted-foreground">
            {nonMatches === 1 ? "non-match" : "non-matches"}
          </span>
        </div>

        {skipped > 0 && (
          <div className="flex items-center gap-1.5">
            <SkipForward className="size-3.5 text-muted-foreground" />
            <span className="tabular-nums text-muted-foreground">
              {skipped}
            </span>
            <span className="text-muted-foreground">skipped</span>
          </div>
        )}
      </div>
    </div>
  );
}
