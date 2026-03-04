import { AlertTriangle, Eye } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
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
import type { Cluster } from "@/types";

interface ClusterListProps {
  clusters: Cluster[];
  onSelectCluster: (id: number) => void;
}

/**
 * Table listing all duplicate clusters found during matching. Each row shows
 * the cluster label, how many records it contains, and whether any transitive
 * conflicts were detected. Conflict clusters are highlighted so the user
 * can prioritize reviewing them.
 */
export function ClusterList({ clusters, onSelectCluster }: ClusterListProps) {
  const conflictCount = clusters.filter((c) => c.has_conflict).length;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Duplicate Clusters</CardTitle>
        <CardDescription>
          {clusters.length} cluster{clusters.length !== 1 ? "s" : ""} found
          {conflictCount > 0 && (
            <span className="ml-1 text-possible">
              ({conflictCount} with conflicts)
            </span>
          )}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {clusters.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">
            No clusters available.
          </p>
        ) : (
          <div className="rounded-md border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Cluster</TableHead>
                  <TableHead className="text-right">Size</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="w-[80px]" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {clusters.map((cluster) => (
                  <TableRow
                    key={cluster.cluster_id}
                    className={cn(
                      cluster.has_conflict && "bg-possible/5",
                    )}
                  >
                    <TableCell className="font-medium tabular-nums">
                      #{cluster.cluster_label}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {cluster.size}
                    </TableCell>
                    <TableCell>
                      {cluster.has_conflict ? (
                        <Badge
                          variant="outline"
                          className="border-possible text-possible"
                        >
                          <AlertTriangle className="mr-1 size-3" />
                          Conflict
                        </Badge>
                      ) : (
                        <Badge variant="secondary">Clean</Badge>
                      )}
                    </TableCell>
                    <TableCell>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => onSelectCluster(cluster.cluster_id)}
                      >
                        <Eye className="mr-1 size-3.5" />
                        View
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
