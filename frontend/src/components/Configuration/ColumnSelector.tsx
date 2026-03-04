import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import type { ColumnProfile } from "@/types";

interface ColumnSelectorProps {
  /** All column profiles from the dataset. */
  profiles: ColumnProfile[];
  /** Currently selected column names. */
  selectedColumns: string[];
  /** Toggle a column's selection state. */
  onToggle: (column: string) => void;
}

/** Readable labels for semantic types. */
const TYPE_LABELS: Record<string, string> = {
  person_name: "Name",
  company_name: "Company",
  email: "Email",
  phone: "Phone",
  street_address: "Address",
  city: "City",
  state: "State",
  postal_code: "ZIP/Postal",
  date: "Date",
  numeric_id: "Numeric ID",
  free_text: "Free Text",
  categorical: "Categorical",
  other: "Other",
};

/**
 * Displays all dataset columns as selectable items. Selected columns
 * are included in the matching configuration; unselected ones are ignored.
 */
export function ColumnSelector({
  profiles,
  selectedColumns,
  onToggle,
}: ColumnSelectorProps) {
  return (
    <div className="space-y-1.5">
      <p className="text-sm text-muted-foreground">
        Select the columns that identify an entity. Only selected columns will
        be compared during matching.
      </p>

      <div className="grid gap-2 sm:grid-cols-2">
        {profiles.map((profile) => {
          const selected = selectedColumns.includes(profile.column_name);

          return (
            <button
              key={profile.column_name}
              type="button"
              onClick={() => onToggle(profile.column_name)}
              className={cn(
                "flex items-center gap-3 rounded-lg border p-3 text-left transition-colors",
                selected
                  ? "border-primary bg-primary/5"
                  : "border-border hover:border-muted-foreground/40"
              )}
            >
              <div
                className={cn(
                  "flex size-5 shrink-0 items-center justify-center rounded border transition-colors",
                  selected
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-muted-foreground/40"
                )}
              >
                {selected && <Check className="size-3.5" />}
              </div>

              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="truncate text-sm font-medium">
                    {profile.column_name}
                  </span>
                  <Badge variant="secondary" className="shrink-0 text-[10px]">
                    {TYPE_LABELS[profile.semantic_type] ?? profile.semantic_type}
                  </Badge>
                </div>
                <p className="mt-0.5 truncate text-xs text-muted-foreground">
                  {profile.unique_count} unique &middot;{" "}
                  {profile.null_count === 0
                    ? "no nulls"
                    : `${profile.null_count} null`}
                </p>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
