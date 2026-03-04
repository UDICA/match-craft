import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "@/components/ui/table";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";

interface ClusterDetailProps {
  /** All records belonging to this cluster. */
  records: Record<string, unknown>[];
  /** Column names to display. */
  columns: string[];
}

/** Format a cell value. Null/undefined renders as a dash. */
function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "\u2014";
  const str = String(value);
  return str.length > 80 ? `${str.slice(0, 77)}...` : str;
}

/**
 * Detail view for a single cluster, showing all member records in a table.
 * Used when the user clicks "View" on a cluster in the cluster list to
 * inspect the individual records that were merged.
 */
export function ClusterDetail({ records, columns }: ClusterDetailProps) {
  if (records.length === 0) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          No records in this cluster.
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Cluster Records</CardTitle>
        <CardDescription>
          {records.length} record{records.length !== 1 ? "s" : ""} in this
          cluster
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-[50px]">#</TableHead>
                {columns.map((col) => (
                  <TableHead key={col} className="whitespace-nowrap">
                    {col}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {records.map((record, idx) => (
                <TableRow key={idx}>
                  <TableCell className="tabular-nums text-muted-foreground">
                    {idx + 1}
                  </TableCell>
                  {columns.map((col) => (
                    <TableCell key={col} className="max-w-[200px] truncate">
                      {formatCell(record[col])}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </CardContent>
    </Card>
  );
}
