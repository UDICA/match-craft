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
  CardContent,
} from "@/components/ui/card";
import type { ScoreDistribution as ScoreDistributionType } from "@/types";

interface ScoreDistributionProps {
  distribution: ScoreDistributionType;
  title: string;
}

/** Map a bin midpoint to a color: green for high, yellow for mid, red for low. */
function binColor(binValue: number): string {
  if (binValue >= 0.7) return "#22c55e"; // match
  if (binValue >= 0.3) return "#eab308"; // possible
  return "#ef4444"; // nonmatch
}

/**
 * Histogram showing the distribution of pair scores. Bins are colored to
 * reflect the match/possible/non-match thresholds so the user can see the
 * separation between populations at a glance.
 */
export function ScoreDistribution({
  distribution,
  title,
}: ScoreDistributionProps) {
  if (!distribution?.bins || !distribution?.counts) return null;
  const { bins, counts } = distribution;

  // Build chart data. Each entry represents one histogram bar.
  // Bin labels use the midpoint between consecutive bin edges.
  const data = counts.map((count, i) => {
    const binStart = bins[i] ?? i;
    const binEnd = bins[i + 1] ?? binStart + 0.1;
    const midpoint = (binStart + binEnd) / 2;

    return {
      label: binStart.toFixed(2),
      count,
      midpoint,
    };
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
            <XAxis
              dataKey="label"
              tick={{ fontSize: 10 }}
              interval="preserveStartEnd"
            />
            <YAxis tick={{ fontSize: 10 }} allowDecimals={false} />
            <Tooltip
              formatter={(value?: number) => [value ?? 0, "Pairs"]}
              labelFormatter={(label: unknown) => `Score: ${label}`}
            />
            <Bar dataKey="count" radius={[2, 2, 0, 0]}>
              {data.map((entry) => (
                <Cell
                  key={entry.label}
                  fill={binColor(entry.midpoint)}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
