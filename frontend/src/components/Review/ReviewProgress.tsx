import { CheckCircle2, XCircle, SkipForward } from "lucide-react";
import { Progress } from "@/components/ui/progress";

interface ReviewProgressProps {
  /** Total pairs to review in this batch. */
  total: number;
  /** Number of pairs the user has acted on (labeled or skipped). */
  reviewed: number;
  /** Number of pairs labeled as matches. */
  matches: number;
  /** Number of pairs labeled as non-matches. */
  nonMatches: number;
}

/**
 * Compact progress indicator showing how far through the review batch the
 * user has progressed, with a mini breakdown of match/non-match/skip counts.
 */
export function ReviewProgress({
  total,
  reviewed,
  matches,
  nonMatches,
}: ReviewProgressProps) {
  const skipped = reviewed - matches - nonMatches;
  const percentage = total > 0 ? (reviewed / total) * 100 : 0;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium">
          Reviewed {reviewed} of {total} pairs
        </span>
        <span className="tabular-nums text-muted-foreground">
          {Math.round(percentage)}%
        </span>
      </div>

      <Progress value={percentage} />

      <div className="flex gap-4 text-xs text-muted-foreground">
        <span className="flex items-center gap-1">
          <CheckCircle2 className="size-3.5 text-match" />
          {matches} matches
        </span>
        <span className="flex items-center gap-1">
          <XCircle className="size-3.5 text-nonmatch" />
          {nonMatches} non-matches
        </span>
        {skipped > 0 && (
          <span className="flex items-center gap-1">
            <SkipForward className="size-3.5 text-missing" />
            {skipped} skipped
          </span>
        )}
      </div>
    </div>
  );
}
