import { Slider } from "@/components/ui/slider";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";

interface ThresholdControlsProps {
  /** Upper threshold: pairs above this are classified as matches. */
  matchThreshold: number;
  /** Lower threshold: pairs below this are classified as non-matches. */
  nonMatchThreshold: number;
  /** Called when either threshold changes. */
  onChange: (upper: number, lower: number) => void;
}

/**
 * Two range sliders for adjusting the match and non-match classification
 * thresholds. Pairs with scores above the upper threshold are confident
 * matches; below the lower threshold are non-matches; between them are
 * "possible matches" for human review. Adjusting thresholds lets the user
 * trade off precision vs. recall in real time.
 */
export function ThresholdControls({
  matchThreshold,
  nonMatchThreshold,
  onChange,
}: ThresholdControlsProps) {
  function handleUpperChange(e: React.ChangeEvent<HTMLInputElement>) {
    const value = parseFloat(e.target.value);
    // Upper threshold must stay above the lower threshold.
    onChange(Math.max(value, nonMatchThreshold + 0.01), nonMatchThreshold);
  }

  function handleLowerChange(e: React.ChangeEvent<HTMLInputElement>) {
    const value = parseFloat(e.target.value);
    // Lower threshold must stay below the upper threshold.
    onChange(matchThreshold, Math.min(value, matchThreshold - 0.01));
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Classification Thresholds</CardTitle>
        <CardDescription>
          Adjust where the boundary sits between matches, possible matches,
          and non-matches.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <label htmlFor="upper-threshold" className="font-medium text-match">
              Match threshold
            </label>
            <span className="tabular-nums text-muted-foreground">
              {matchThreshold.toFixed(2)}
            </span>
          </div>
          <Slider
            id="upper-threshold"
            min={0.1}
            max={0.99}
            step={0.01}
            value={matchThreshold}
            onChange={handleUpperChange}
          />
          <p className="text-xs text-muted-foreground">
            Pairs scoring above this are classified as matches.
          </p>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <label htmlFor="lower-threshold" className="font-medium text-nonmatch">
              Non-match threshold
            </label>
            <span className="tabular-nums text-muted-foreground">
              {nonMatchThreshold.toFixed(2)}
            </span>
          </div>
          <Slider
            id="lower-threshold"
            min={0.01}
            max={0.9}
            step={0.01}
            value={nonMatchThreshold}
            onChange={handleLowerChange}
          />
          <p className="text-xs text-muted-foreground">
            Pairs scoring below this are dismissed as non-matches.
          </p>
        </div>

        <div className="rounded-md bg-muted/50 p-3 text-xs text-muted-foreground">
          Pairs between{" "}
          <strong className="text-foreground">{nonMatchThreshold.toFixed(2)}</strong>{" "}
          and{" "}
          <strong className="text-foreground">{matchThreshold.toFixed(2)}</strong>{" "}
          are classified as possible matches for manual review.
        </div>
      </CardContent>
    </Card>
  );
}
