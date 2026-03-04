import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from "@/components/ui/card";
import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "@/components/ui/table";
import type { GoldenRecord } from "@/types";

interface GoldenRecordEditorProps {
  /** The golden record with current overrides. */
  goldenRecord: GoldenRecord;
  /** All source records in this cluster. */
  records: Record<string, unknown>[];
  /** Column names to display as rows. */
  columns: string[];
  /** Called when the user selects a different value for a field. */
  onOverride: (field: string, value: unknown) => void;
}

/** Format a cell value for display. */
function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "\u2014";
  const str = String(value);
  return str.length > 60 ? `${str.slice(0, 57)}...` : str;
}

/**
 * Editor for golden records within a duplicate cluster. Displays fields as
 * rows, source records as columns, and the current golden record (merged
 * result) as a highlighted first column. The user can click any source cell
 * to select that value as the golden record value for that field.
 */
export function GoldenRecordEditor({
  goldenRecord,
  records,
  columns,
  onOverride,
}: GoldenRecordEditorProps) {
  /**
   * For each field, determine which source record index the current golden
   * value matches. Returns -1 if it matches the suggested golden value (no
   * override) or doesn't match any source exactly.
   */
  function selectedSourceIndex(field: string): number {
    const goldenValue = goldenRecord.golden_record[field];
    return records.findIndex((r) => r[field] === goldenValue);
  }

  function handleAcceptAll() {
    // Accepting all means keeping the suggestions as-is (no overrides needed).
    // This is effectively a no-op if no changes have been made, but signals
    // intent in the parent component.
    for (const field of columns) {
      onOverride(field, goldenRecord.golden_record[field]);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">
          Golden Record &mdash; Cluster #{goldenRecord.cluster_id}
        </CardTitle>
        <CardDescription>
          Click any source value to use it in the merged record. The highlighted
          column shows the current golden record.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-[140px]">Field</TableHead>
                <TableHead className="bg-primary/5 font-semibold">
                  Golden Record
                </TableHead>
                {records.map((_, idx) => (
                  <TableHead key={idx}>Record {idx + 1}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {columns.map((field) => {
                const selected = selectedSourceIndex(field);
                return (
                  <TableRow key={field}>
                    <TableCell className="font-medium">{field}</TableCell>
                    <TableCell className="bg-primary/5 font-medium">
                      {formatValue(goldenRecord.golden_record[field])}
                    </TableCell>
                    {records.map((record, idx) => {
                      const isSelected = idx === selected;

                      return (
                        <TableCell
                          key={idx}
                          className={cn(
                            "cursor-pointer transition-colors hover:bg-muted",
                            isSelected && "bg-match/10 ring-1 ring-inset ring-match/30",
                          )}
                          onClick={() => onOverride(field, record[field])}
                          role="button"
                          tabIndex={0}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              onOverride(field, record[field]);
                            }
                          }}
                        >
                          <span className="flex items-center gap-1">
                            {isSelected && (
                              <Check className="size-3 shrink-0 text-match" />
                            )}
                            {formatValue(record[field])}
                          </span>
                        </TableCell>
                      );
                    })}
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
      </CardContent>
      <CardFooter>
        <Button onClick={handleAcceptAll}>
          <Check className="mr-1 size-4" />
          Accept All Suggestions
        </Button>
      </CardFooter>
    </Card>
  );
}
