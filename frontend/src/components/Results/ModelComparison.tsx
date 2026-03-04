import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";
import type { ScoreDistribution } from "@/types";

interface ModelComparisonProps {
  /** Fellegi-Sunter score distribution (Phase 1). */
  fsResults?: ScoreDistribution;
  /** Supervised model score distribution (Phase 2). */
  modelResults?: ScoreDistribution;
}

function binColor(midpoint: number): string {
  if (midpoint >= 0.7) return "#22c55e";
  if (midpoint >= 0.3) return "#eab308";
  return "#ef4444";
}

/** Build chart data from a ScoreDistribution, keyed by the given field name. */
function buildDistData(
  dist: ScoreDistribution,
  key: string,
): Record<string, unknown>[] {
  return dist.counts.map((count, i) => {
    const binStart = dist.bins[i] ?? i;
    const binEnd = dist.bins[i + 1] ?? binStart + 0.1;
    const midpoint = (binStart + binEnd) / 2;

    return {
      label: binStart.toFixed(2),
      midpoint,
      [key]: count,
    };
  });
}

/**
 * Side-by-side comparison of score distributions before and after the
 * supervised model, illustrating how the model produces sharper separation
 * (more bimodal distribution) than Fellegi-Sunter alone.
 */
export function ModelComparison({
  fsResults,
  modelResults,
}: ModelComparisonProps) {
  if (!fsResults && !modelResults) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          No score distributions available yet.
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">
          Fellegi-Sunter vs. Supervised Model
        </CardTitle>
        <CardDescription>
          The supervised model typically produces sharper separation between
          matches and non-matches than Fellegi-Sunter alone.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid gap-6 lg:grid-cols-2">
          {fsResults && (
            <div>
              <p className="mb-2 text-xs font-medium text-muted-foreground">
                Fellegi-Sunter Scores
              </p>
              <ResponsiveContainer width="100%" height={180}>
                <BarChart
                  data={buildDistData(fsResults, "count")}
                  margin={{ top: 4, right: 8, bottom: 0, left: 0 }}
                >
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 9 }}
                    interval="preserveStartEnd"
                  />
                  <YAxis tick={{ fontSize: 9 }} allowDecimals={false} />
                  <Tooltip
                    formatter={(value?: number) => [value ?? 0, "Pairs"]}
                    labelFormatter={(l: unknown) => `Score: ${l}`}
                  />
                  <Bar dataKey="count" radius={[2, 2, 0, 0]}>
                    {buildDistData(fsResults, "count").map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={binColor(entry.midpoint as number)}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {modelResults && (
            <div>
              <p className="mb-2 text-xs font-medium text-muted-foreground">
                Supervised Model Scores
              </p>
              <ResponsiveContainer width="100%" height={180}>
                <BarChart
                  data={buildDistData(modelResults, "count")}
                  margin={{ top: 4, right: 8, bottom: 0, left: 0 }}
                >
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 9 }}
                    interval="preserveStartEnd"
                  />
                  <YAxis tick={{ fontSize: 9 }} allowDecimals={false} />
                  <Tooltip
                    formatter={(value?: number) => [value ?? 0, "Pairs"]}
                    labelFormatter={(l: unknown) => `Score: ${l}`}
                  />
                  <Bar dataKey="count" radius={[2, 2, 0, 0]}>
                    {buildDistData(modelResults, "count").map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={binColor(entry.midpoint as number)}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
