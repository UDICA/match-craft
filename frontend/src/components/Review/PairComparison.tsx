import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "@/components/ui/table";
import { FieldSimilarity } from "./FieldSimilarity";
import type { PairForReview } from "@/types";

interface PairComparisonProps {
  pair: PairForReview;
}

/** Format a cell value for display. Null/empty renders as a dash. */
function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "\u2014";
  return String(value);
}

/**
 * Determines the best similarity score for a field by scanning the features
 * dictionary for keys that contain the field name. Returns the highest
 * continuous (numeric, 0-1 range) score found, or checks for boolean exact
 * match flags as a fallback.
 */
function getFieldScore(
  fieldName: string,
  features: Record<string, number | boolean>,
): number | null {
  const lowerField = fieldName.toLowerCase();
  let bestScore: number | null = null;

  for (const [key, value] of Object.entries(features)) {
    if (!key.toLowerCase().includes(lowerField)) continue;

    // Skip "either_missing" flags — they indicate data absence, not similarity.
    if (key.includes("either_missing")) continue;

    if (typeof value === "number" && value >= 0 && value <= 1) {
      if (bestScore === null || value > bestScore) {
        bestScore = value;
      }
    }

    // Boolean exact-match or phonetic-match flags map to 1.0 / 0.0.
    if (typeof value === "boolean" && key.includes("exact")) {
      const boolScore = value ? 1.0 : 0.0;
      if (bestScore === null || boolScore > bestScore) {
        bestScore = boolScore;
      }
    }
  }

  return bestScore;
}

/**
 * Checks whether either record has a missing (null/empty) value for the
 * given field, either by inspecting the feature flags or the raw values.
 */
function isFieldMissing(
  fieldName: string,
  recordA: Record<string, unknown>,
  recordB: Record<string, unknown>,
  features: Record<string, number | boolean>,
): boolean {
  const lowerField = fieldName.toLowerCase();

  // Check _either_missing feature flag first.
  for (const [key, value] of Object.entries(features)) {
    if (
      key.toLowerCase().includes(lowerField) &&
      key.includes("either_missing") &&
      value === true
    ) {
      return true;
    }
  }

  // Fall back to checking raw values.
  const a = recordA[fieldName];
  const b = recordB[fieldName];
  return (
    a === null ||
    a === undefined ||
    a === "" ||
    b === null ||
    b === undefined ||
    b === ""
  );
}

type SimilarityBand = "match" | "possible" | "nonmatch" | "missing";

function classifyField(
  fieldName: string,
  pair: PairForReview,
): SimilarityBand {
  if (isFieldMissing(fieldName, pair.record_a, pair.record_b, pair.features)) {
    return "missing";
  }

  const score = getFieldScore(fieldName, pair.features);
  if (score === null) return "missing";
  if (score >= 0.85) return "match";
  if (score >= 0.5) return "possible";
  return "nonmatch";
}

const BAND_STYLES: Record<SimilarityBand, string> = {
  match: "bg-match/10 text-match",
  possible: "bg-possible/10 text-possible",
  nonmatch: "bg-nonmatch/10 text-nonmatch",
  missing: "bg-missing/10 text-missing",
};

/**
 * Side-by-side comparison of two records in a candidate pair. Each field is
 * displayed as a row with color-coding based on the computed similarity
 * features: green for strong agreement, yellow for partial, red for
 * disagreement, gray when data is missing.
 */
export function PairComparison({ pair }: PairComparisonProps) {
  const overallScore = pair.model_score ?? pair.fs_score;
  const scoreLabel = pair.model_score != null ? "Model Score" : "FS Score";

  // Derive field names from the union of both records' keys.
  const fieldNames = Array.from(
    new Set([
      ...Object.keys(pair.record_a),
      ...Object.keys(pair.record_b),
    ]),
  );

  return (
    <div className="space-y-3">
      {/* Overall score header */}
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-muted-foreground">
          Pair #{pair.pair_id}
        </p>
        {overallScore != null && (
          <Badge
            variant="outline"
            className="tabular-nums text-sm"
          >
            {scoreLabel}: {overallScore.toFixed(3)}
          </Badge>
        )}
      </div>

      {/* Comparison table */}
      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-[160px]">Field</TableHead>
              <TableHead>Record A</TableHead>
              <TableHead>Record B</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {fieldNames.map((field) => {
              const band = classifyField(field, pair);

              return (
                <TableRow key={field} className="group">
                  <TableCell className="font-medium">{field}</TableCell>
                  <TableCell
                    className={cn("max-w-[240px] truncate", BAND_STYLES[band])}
                  >
                    {formatValue(pair.record_a[field])}
                  </TableCell>
                  <TableCell
                    className={cn("max-w-[240px] truncate", BAND_STYLES[band])}
                  >
                    {formatValue(pair.record_b[field])}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {/* Expandable feature detail per field */}
      <details className="text-sm">
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
          Show similarity features
        </summary>
        <div className="mt-2 space-y-2">
          {fieldNames.map((field) => (
            <FieldSimilarity
              key={field}
              fieldName={field}
              features={pair.features}
            />
          ))}
        </div>
      </details>
    </div>
  );
}
