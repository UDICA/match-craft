import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "@/components/ui/table";

interface DataPreviewProps {
  columns: string[];
  rows: Record<string, unknown>[];
}

/** Maximum number of rows shown in the preview table. */
const MAX_PREVIEW_ROWS = 10;

/** Truncate long cell values so the table stays readable. */
function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "\u2014";
  const str = String(value);
  return str.length > 60 ? `${str.slice(0, 57)}...` : str;
}

export function DataPreview({ columns, rows }: DataPreviewProps) {
  const visibleRows = rows.slice(0, MAX_PREVIEW_ROWS);

  if (columns.length === 0) {
    return (
      <p className="py-4 text-center text-sm text-muted-foreground">
        No data to preview.
      </p>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium">Data Preview</p>
        <p className="text-xs text-muted-foreground">
          Showing {visibleRows.length} of {rows.length} rows
        </p>
      </div>

      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              {columns.map((col) => (
                <TableHead key={col} className="whitespace-nowrap">
                  {col}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {visibleRows.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={columns.length}
                  className="h-16 text-center text-muted-foreground"
                >
                  No rows.
                </TableCell>
              </TableRow>
            ) : (
              visibleRows.map((row, rowIdx) => (
                <TableRow key={rowIdx}>
                  {columns.map((col) => (
                    <TableCell key={col} className="max-w-[200px] truncate">
                      {formatCell(row[col])}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
