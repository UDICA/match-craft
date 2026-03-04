import {
  FileSpreadsheet,
  FileText,
  BrainCircuit,
  ClipboardList,
  Database,
  Download,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";
import { getExportUrl } from "@/services/api";
import type { ExportType } from "@/types";

interface ExportPanelProps {
  datasetId: number;
}

interface ExportOption {
  type: ExportType;
  title: string;
  description: string;
  icon: React.ReactNode;
}

const EXPORT_OPTIONS: ExportOption[] = [
  {
    type: "deduplicated",
    title: "Deduplicated CSV",
    description:
      "Golden records only. One row per unique entity, with cluster IDs. Ready to import into your clean database.",
    icon: <FileSpreadsheet className="size-5 text-match" />,
  },
  {
    type: "full",
    title: "Full CSV with Clusters",
    description:
      "All original records with cluster_id and is_duplicate columns appended. Nothing removed, everything labeled.",
    icon: <Database className="size-5 text-primary" />,
  },
  {
    type: "report",
    title: "Match Report",
    description:
      "Every compared pair with feature vectors, Fellegi-Sunter scores, model probabilities, classifications, and review decisions.",
    icon: <FileText className="size-5 text-possible" />,
  },
  {
    type: "model",
    title: "Trained Model",
    description:
      "Serialized LightGBM model and feature configuration. Reuse on future data from the same source without re-labeling.",
    icon: <BrainCircuit className="size-5 text-primary" />,
  },
  {
    type: "audit",
    title: "Audit Summary",
    description:
      "Full methodology report: configuration, blocking stats, labeling set composition, model performance, and all review decisions.",
    icon: <ClipboardList className="size-5 text-muted-foreground" />,
  },
];

/**
 * Export panel presenting all available export formats as cards. Each card
 * describes what the export contains and provides a download link. The
 * download URLs point directly to the backend export endpoints.
 */
export function ExportPanel({ datasetId }: ExportPanelProps) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-medium">Export Results</h3>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Download your deduplicated data, match reports, and model artifacts.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {EXPORT_OPTIONS.map((option) => (
          <Card key={option.type}>
            <CardHeader className="flex flex-row items-start gap-3 pb-2">
              <span className="mt-0.5 shrink-0">{option.icon}</span>
              <div>
                <CardTitle className="text-sm">{option.title}</CardTitle>
              </div>
            </CardHeader>
            <CardContent>
              <CardDescription className="text-xs">
                {option.description}
              </CardDescription>
            </CardContent>
            <div className="px-6 pb-4">
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                asChild
              >
                <a
                  href={getExportUrl(datasetId, option.type)}
                  download
                >
                  <Download className="mr-1.5 size-3.5" />
                  Download
                </a>
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
