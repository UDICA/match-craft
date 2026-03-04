import { useState } from "react";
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
import { Select, SelectOption } from "@/components/ui/select";
import type { ColumnProfile as ColumnProfileType, SemanticType } from "@/types";

interface ColumnProfileProps {
  profiles: ColumnProfileType[];
  onTypeChange: (column: string, newType: SemanticType) => void;
}

const SEMANTIC_TYPES: { value: SemanticType; label: string }[] = [
  { value: "person_name", label: "Person Name" },
  { value: "company_name", label: "Company Name" },
  { value: "email", label: "Email" },
  { value: "phone", label: "Phone" },
  { value: "street_address", label: "Street Address" },
  { value: "city", label: "City" },
  { value: "state", label: "State" },
  { value: "postal_code", label: "Postal Code" },
  { value: "date", label: "Date" },
  { value: "numeric_id", label: "Numeric ID" },
  { value: "free_text", label: "Free Text" },
  { value: "categorical", label: "Categorical" },
  { value: "other", label: "Other" },
];

/** Color mapping for semantic type badges. */
function typeColor(type: SemanticType): string {
  const colors: Partial<Record<SemanticType, string>> = {
    person_name: "bg-blue-100 text-blue-800 border-blue-200",
    company_name: "bg-violet-100 text-violet-800 border-violet-200",
    email: "bg-amber-100 text-amber-800 border-amber-200",
    phone: "bg-emerald-100 text-emerald-800 border-emerald-200",
    street_address: "bg-orange-100 text-orange-800 border-orange-200",
    city: "bg-teal-100 text-teal-800 border-teal-200",
    state: "bg-teal-100 text-teal-800 border-teal-200",
    postal_code: "bg-cyan-100 text-cyan-800 border-cyan-200",
    date: "bg-rose-100 text-rose-800 border-rose-200",
    numeric_id: "bg-slate-100 text-slate-800 border-slate-200",
  };
  return colors[type] ?? "bg-gray-100 text-gray-800 border-gray-200";
}

function typeLabel(type: SemanticType): string {
  return (
    SEMANTIC_TYPES.find((t) => t.value === type)?.label ??
    type.replace(/_/g, " ")
  );
}

export function ColumnProfile({ profiles, onTypeChange }: ColumnProfileProps) {
  /** Track which column has its type selector open (null = none). */
  const [editingColumn, setEditingColumn] = useState<string | null>(null);

  if (profiles.length === 0) {
    return (
      <p className="py-4 text-center text-sm text-muted-foreground">
        No column profiles available.
      </p>
    );
  }

  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">Column Profiles</p>

      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Column</TableHead>
              <TableHead>Detected Type</TableHead>
              <TableHead className="text-right">Nulls</TableHead>
              <TableHead className="text-right">Unique</TableHead>
              <TableHead>Sample Values</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {profiles.map((profile) => {
              const isEditing = editingColumn === profile.column_name;

              return (
                <TableRow key={profile.column_name}>
                  <TableCell className="whitespace-nowrap font-medium">
                    {profile.column_name}
                  </TableCell>

                  <TableCell>
                    {isEditing ? (
                      <Select
                        value={profile.semantic_type}
                        onChange={(e) => {
                          onTypeChange(
                            profile.column_name,
                            e.target.value as SemanticType
                          );
                          setEditingColumn(null);
                        }}
                        onBlur={() => setEditingColumn(null)}
                        // eslint-disable-next-line jsx-a11y/no-autofocus
                        autoFocus
                        className="w-40"
                      >
                        {SEMANTIC_TYPES.map((st) => (
                          <SelectOption key={st.value} value={st.value}>
                            {st.label}
                          </SelectOption>
                        ))}
                      </Select>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setEditingColumn(profile.column_name)}
                        title="Click to change detected type"
                      >
                        <Badge
                          variant="outline"
                          className={cn(
                            "cursor-pointer transition-colors hover:opacity-80",
                            typeColor(profile.semantic_type)
                          )}
                        >
                          {typeLabel(profile.semantic_type)}
                        </Badge>
                      </button>
                    )}
                  </TableCell>

                  <TableCell className="text-right tabular-nums">
                    {profile.null_count.toLocaleString()}
                  </TableCell>

                  <TableCell className="text-right tabular-nums">
                    {profile.unique_count.toLocaleString()}
                  </TableCell>

                  <TableCell className="max-w-[260px]">
                    <span className="truncate text-xs text-muted-foreground">
                      {profile.sample_values.slice(0, 3).join(", ")}
                    </span>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      <p className="text-xs text-muted-foreground">
        Click any detected type badge to override it.
      </p>
    </div>
  );
}
