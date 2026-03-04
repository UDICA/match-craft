import { cn } from "@/lib/utils";
import { Check } from "lucide-react";
import type { SemanticType } from "@/types";

interface MethodSelectorProps {
  /** Column name (displayed as a heading). */
  column: string;
  /** Detected semantic type — drives which methods are available. */
  semanticType: SemanticType;
  /** Currently selected method identifiers. */
  selectedMethods: string[];
  /** Called when the set of selected methods changes. */
  onChange: (methods: string[]) => void;
}

/**
 * Available similarity methods per semantic type. Each method becomes an
 * independent comparison feature for the supervised model, so selecting
 * multiple methods per column is encouraged.
 */
const METHODS_BY_TYPE: Record<string, string[]> = {
  person_name: [
    "jaro_winkler",
    "levenshtein",
    "exact",
    "contains",
    "startswith",
    "soundex",
    "metaphone",
    "cosine_ngram",
    "token_overlap",
  ],
  company_name: [
    "jaro_winkler",
    "levenshtein",
    "exact",
    "contains",
    "token_overlap",
    "cosine_ngram",
  ],
  email: ["exact", "domain_match", "local_jaro_winkler"],
  phone: ["exact_digits", "digit_overlap", "transposed"],
  street_address: [
    "jaro_winkler",
    "normalized_exact",
    "contains",
    "token_overlap",
  ],
  city: ["jaro_winkler", "exact"],
  state: ["exact"],
  postal_code: ["exact", "prefix"],
  date: ["exact", "diff_days", "within_tolerance"],
  numeric_id: ["exact", "abs_diff", "rel_diff"],
  free_text: ["jaro_winkler", "cosine_ngram", "token_overlap"],
  categorical: ["exact"],
  other: ["jaro_winkler", "exact"],
};

/**
 * Default methods that are pre-selected when a column is first added
 * to the configuration. Covers the most common and cost-effective
 * comparisons for each type.
 */
const DEFAULTS_BY_TYPE: Record<string, string[]> = {
  person_name: ["jaro_winkler", "exact", "soundex"],
  company_name: ["jaro_winkler", "exact", "token_overlap"],
  email: ["exact", "domain_match"],
  phone: ["exact_digits", "digit_overlap"],
  street_address: ["jaro_winkler", "token_overlap"],
  city: ["jaro_winkler", "exact"],
  state: ["exact"],
  postal_code: ["exact"],
  date: ["exact", "diff_days"],
  numeric_id: ["exact"],
  free_text: ["cosine_ngram", "token_overlap"],
  categorical: ["exact"],
  other: ["jaro_winkler", "exact"],
};

/** Readable labels for method identifiers. */
const METHOD_LABELS: Record<string, string> = {
  jaro_winkler: "Jaro-Winkler",
  levenshtein: "Levenshtein",
  exact: "Exact Match",
  contains: "Contains",
  startswith: "Starts With",
  soundex: "Soundex",
  metaphone: "Metaphone",
  cosine_ngram: "Cosine N-gram",
  token_overlap: "Token Overlap",
  domain_match: "Domain Match",
  local_jaro_winkler: "Local-part Jaro-Winkler",
  exact_digits: "Exact Digits",
  digit_overlap: "Digit Overlap",
  transposed: "Transposed Digits",
  normalized_exact: "Normalized Exact",
  prefix: "Prefix Match",
  diff_days: "Day Difference",
  within_tolerance: "Within Tolerance",
  abs_diff: "Absolute Difference",
  rel_diff: "Relative Difference",
};

/** Brief tooltips explaining what a method does. */
const METHOD_HINTS: Record<string, string> = {
  jaro_winkler: "Edit-distance score weighted toward prefix matches — good for short strings like names",
  levenshtein: "Normalized edit distance — counts insertions, deletions, substitutions",
  exact: "Case-insensitive exact equality after trimming",
  contains: "One value fully contains the other (e.g. 'Robert' vs 'Rob')",
  startswith: "One value is a prefix of the other (e.g. 'J.' vs 'John')",
  soundex: "Phonetic code match — catches different spellings that sound alike",
  metaphone: "More refined phonetic match than Soundex",
  cosine_ngram: "Character n-gram overlap — handles typos in longer strings",
  token_overlap: "Jaccard similarity of word tokens",
  domain_match: "Same email domain (e.g. both @gmail.com)",
  local_jaro_winkler: "Jaro-Winkler on the local part before @",
  exact_digits: "Same digits after stripping formatting",
  digit_overlap: "Proportion of matching digits",
  transposed: "Same digits in different order",
  normalized_exact: "Exact match after address normalization (St/Street, Ave/Avenue)",
  prefix: "Shared leading characters (e.g. first 3 digits of ZIP)",
  diff_days: "Absolute difference in days between two dates",
  within_tolerance: "Whether dates fall within a configurable tolerance window",
  abs_diff: "Absolute numeric difference",
  rel_diff: "Relative numeric difference",
};

/**
 * Returns the default methods for a semantic type. If the caller already
 * has a non-empty selection this function is not used — defaults only
 * apply on first render.
 */
export function getDefaultMethods(semanticType: SemanticType): string[] {
  return DEFAULTS_BY_TYPE[semanticType] ?? ["exact"];
}

/**
 * Shows the available similarity methods for a given column. Each method
 * is a checkbox — multiple methods per column are typical and produce
 * independent features for the supervised model.
 */
export function MethodSelector({
  column,
  semanticType,
  selectedMethods,
  onChange,
}: MethodSelectorProps) {
  const available = METHODS_BY_TYPE[semanticType] ?? METHODS_BY_TYPE.other;

  function toggle(method: string) {
    if (selectedMethods.includes(method)) {
      onChange(selectedMethods.filter((m) => m !== method));
    } else {
      onChange([...selectedMethods, method]);
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-medium">
          Similarity methods for{" "}
          <span className="font-semibold">{column}</span>
        </h4>
        <span className="text-xs text-muted-foreground">
          {selectedMethods.length} selected
        </span>
      </div>
      <p className="text-xs text-muted-foreground">
        Each method becomes a feature for the model. Selecting multiple methods
        gives the classifier richer signal.
      </p>

      <div className="grid gap-1.5 sm:grid-cols-2">
        {available.map((method) => {
          const active = selectedMethods.includes(method);

          return (
            <button
              key={method}
              type="button"
              title={METHOD_HINTS[method]}
              onClick={() => toggle(method)}
              className={cn(
                "flex items-center gap-2.5 rounded-md border px-3 py-2 text-left text-sm transition-colors",
                active
                  ? "border-primary/60 bg-primary/5"
                  : "border-transparent hover:bg-muted/50"
              )}
            >
              <div
                className={cn(
                  "flex size-4 shrink-0 items-center justify-center rounded-sm border transition-colors",
                  active
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-muted-foreground/40"
                )}
              >
                {active && <Check className="size-3" />}
              </div>

              <div className="min-w-0">
                <span className="block truncate font-medium">
                  {METHOD_LABELS[method] ?? method}
                </span>
                {METHOD_HINTS[method] && (
                  <span className="block truncate text-[11px] text-muted-foreground">
                    {METHOD_HINTS[method]}
                  </span>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
