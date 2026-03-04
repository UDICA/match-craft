import { cn } from "@/lib/utils";

interface FieldSelectorProps {
  /** Field name displayed as a label. */
  fieldName: string;
  /** Values from each source record for this field. */
  values: unknown[];
  /** Index of the currently selected value. */
  selectedIndex: number;
  /** Called when the user selects a different source value. */
  onSelect: (index: number) => void;
}

/** Format a value for display. */
function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "\u2014";
  return String(value);
}

/**
 * Inline radio-button-style selector for choosing which source record's
 * value to use as the golden record value for a given field. Each option
 * shows the source value with a radio indicator; the currently selected
 * option is highlighted.
 */
export function FieldSelector({
  fieldName,
  values,
  selectedIndex,
  onSelect,
}: FieldSelectorProps) {
  return (
    <fieldset className="space-y-1">
      <legend className="text-xs font-medium text-muted-foreground">
        {fieldName}
      </legend>
      <div className="flex flex-col gap-1">
        {values.map((value, idx) => {
          const isSelected = idx === selectedIndex;

          return (
            <button
              key={idx}
              type="button"
              onClick={() => onSelect(idx)}
              className={cn(
                "flex items-center gap-2 rounded-md border px-3 py-1.5 text-left text-sm transition-colors",
                isSelected
                  ? "border-match bg-match/10 text-foreground"
                  : "border-border hover:border-muted-foreground/40",
              )}
            >
              {/* Radio indicator */}
              <span
                className={cn(
                  "flex size-4 shrink-0 items-center justify-center rounded-full border",
                  isSelected
                    ? "border-match"
                    : "border-muted-foreground/40",
                )}
              >
                {isSelected && (
                  <span className="size-2 rounded-full bg-match" />
                )}
              </span>

              <span className="truncate">
                {formatValue(value)}
              </span>

              <span className="ml-auto shrink-0 text-xs text-muted-foreground">
                Record {idx + 1}
              </span>
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
