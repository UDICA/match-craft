import { cn } from "@/lib/utils";

interface FieldSimilarityProps {
  /** The field name to filter features by. */
  fieldName: string;
  /** Full features dictionary from the pair. */
  features: Record<string, number | boolean>;
}

/** Format a feature value for display. */
function formatFeatureValue(value: number | boolean): string {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Number.isInteger(value)) return String(value);
  return value.toFixed(4);
}

/**
 * Compact list of all computed similarity features for a single field.
 * Filters the full features dictionary by keys that contain the field name.
 * Useful for inspecting exactly which signals the model sees for a
 * given column — Jaro-Winkler scores, phonetic matches, contains flags, etc.
 */
export function FieldSimilarity({ fieldName, features }: FieldSimilarityProps) {
  const lowerField = fieldName.toLowerCase();

  const relevantFeatures = Object.entries(features).filter(([key]) =>
    key.toLowerCase().includes(lowerField),
  );

  if (relevantFeatures.length === 0) return null;

  return (
    <div className="rounded-md border px-3 py-2">
      <p className="mb-1 text-xs font-semibold">{fieldName}</p>
      <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 sm:grid-cols-3">
        {relevantFeatures.map(([key, value]) => (
          <div key={key} className="flex items-center justify-between gap-2">
            <span className="truncate text-xs text-muted-foreground">
              {key}
            </span>
            <span
              className={cn(
                "shrink-0 text-xs font-medium tabular-nums",
                typeof value === "boolean" && value && "text-match",
                typeof value === "boolean" && !value && "text-nonmatch",
                typeof value === "number" &&
                  value >= 0.85 &&
                  value <= 1 &&
                  "text-match",
                typeof value === "number" &&
                  value >= 0.5 &&
                  value < 0.85 &&
                  "text-possible",
                typeof value === "number" &&
                  value >= 0 &&
                  value < 0.5 &&
                  "text-nonmatch",
              )}
            >
              {formatFeatureValue(value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
