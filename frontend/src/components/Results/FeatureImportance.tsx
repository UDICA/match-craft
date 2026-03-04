import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";
import type { FeatureImportance as FeatureImportanceType } from "@/types";

interface FeatureImportanceProps {
  features: FeatureImportanceType[];
}

/** Maximum number of features to display. Keeps the chart readable. */
const MAX_FEATURES = 15;

/**
 * Horizontal bar chart of LightGBM feature importances, sorted by
 * importance descending. Shows which comparison features the model found
 * most predictive for this specific dataset — e.g. email_exact, phone_digit_overlap,
 * last_name_jaro_winkler.
 */
export function FeatureImportance({ features }: FeatureImportanceProps) {
  const sorted = [...features]
    .sort((a, b) => b.importance - a.importance)
    .slice(0, MAX_FEATURES);

  // Recharts horizontal bar charts render bottom-to-top, so reverse for
  // correct visual ordering (most important at the top).
  const data = [...sorted].reverse();

  const barHeight = 28;
  const chartHeight = data.length * barHeight + 40;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Feature Importance</CardTitle>
        <CardDescription>
          Top {sorted.length} features by predictive value
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={chartHeight}>
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 0, right: 16, bottom: 0, left: 0 }}
          >
            <XAxis
              type="number"
              tick={{ fontSize: 10 }}
              domain={[0, "auto"]}
            />
            <YAxis
              type="category"
              dataKey="feature"
              tick={{ fontSize: 10 }}
              width={180}
            />
            <Tooltip
              formatter={(value?: number) => [value?.toFixed(4) ?? "", "Importance"]}
            />
            <Bar
              dataKey="importance"
              fill="#171717"
              radius={[0, 3, 3, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
