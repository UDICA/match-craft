import { useEffect, useRef } from "react";
import {
  Loader2,
  CheckCircle2,
  AlertCircle,
  Layers,
  GitCompareArrows,
  BarChart3,
  Tags,
  Cpu,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { useAppStore } from "@/hooks/useAppStore";
import { getStatus } from "@/services/api";
// Phase info uses string keys to handle all backend phases gracefully

/** Readable labels and icons for each processing phase. */
const PHASE_INFO: Record<
  string,
  { label: string; icon: React.ComponentType<{ className?: string }> }
> = {
  blocking: { label: "Generating blocking keys", icon: Layers },
  comparing: { label: "Computing comparison features", icon: GitCompareArrows },
  features: { label: "Computing comparison features", icon: GitCompareArrows },
  fellegi_sunter: { label: "Running Fellegi-Sunter scoring", icon: BarChart3 },
  classification: { label: "Classifying pairs", icon: Tags },
  labeling_set: { label: "Selecting labeling set", icon: Tags },
  labeling_ready: { label: "Labeling set ready", icon: CheckCircle2 },
  training: { label: "Training model", icon: Cpu },
  trained: { label: "Model trained", icon: CheckCircle2 },
  prediction: { label: "Generating predictions", icon: Cpu },
  clustering: { label: "Clustering matches", icon: Layers },
  complete: { label: "Processing complete", icon: CheckCircle2 },
  failed: { label: "Processing failed", icon: AlertCircle },
  error: { label: "Processing failed", icon: AlertCircle },
};

/**
 * Polls the backend for processing status every 2 seconds and displays
 * progress. Auto-navigates to the labeling step when Phase 1 completes
 * or shows an error if processing fails.
 */
export function ProgressView() {
  const datasetId = useAppStore((s) => s.datasetId);
  const status = useAppStore((s) => s.processingStatus);
  const setProcessingStatus = useAppStore((s) => s.setProcessingStatus);
  const setStep = useAppStore((s) => s.setStep);
  const setError = useAppStore((s) => s.setError);

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const errorCountRef = useRef(0);

  useEffect(() => {
    if (!datasetId) return;

    async function poll() {
      try {
        const result = await getStatus(datasetId!);
        errorCountRef.current = 0; // Reset on success
        setProcessingStatus(result);

        if (result.phase === "complete" || result.phase === "labeling_ready") {
          if (intervalRef.current) {
            clearInterval(intervalRef.current);
            intervalRef.current = null;
          }
          // Brief pause so the user sees the completion state
          setTimeout(() => setStep("labeling"), 800);
        }

        if (result.phase === "error" || result.phase === "failed") {
          if (intervalRef.current) {
            clearInterval(intervalRef.current);
            intervalRef.current = null;
          }
          setError(result.message);
        }
      } catch {
        // Tolerate transient errors — only give up after 5 consecutive failures
        errorCountRef.current += 1;
        if (errorCountRef.current >= 5) {
          setError("Lost connection to server. Please try again.");
          if (intervalRef.current) {
            clearInterval(intervalRef.current);
            intervalRef.current = null;
          }
        }
      }
    }

    // Initial fetch then poll every 2 seconds
    poll();
    intervalRef.current = setInterval(poll, 2000);

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [datasetId, setProcessingStatus, setStep, setError]);

  const phase = status?.phase ?? "blocking";
  const phaseInfo = PHASE_INFO[phase] ?? PHASE_INFO.blocking;
  const PhaseIcon = phaseInfo.icon;
  const progressRaw = status?.progress ?? 0;
  // Backend returns 0-1, UI needs 0-100
  const progress = Math.round(progressRaw * 100);
  const isComplete = phase === "complete" || phase === "labeling_ready";
  const isError = phase === "error" || phase === "failed";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          {isError ? (
            <AlertCircle className="size-4 text-destructive" />
          ) : isComplete ? (
            <CheckCircle2 className="size-4 text-green-600" />
          ) : (
            <Loader2 className="size-4 animate-spin" />
          )}
          Phase 1: Unsupervised Scoring
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        {/* Current phase indicator */}
        <div className="flex items-center gap-3">
          <PhaseIcon className="size-5 text-muted-foreground" />
          <div className="flex-1">
            <p className="text-sm font-medium">{phaseInfo.label}</p>
            {status?.message && (
              <p className="mt-0.5 text-xs text-muted-foreground">
                {status.message}
              </p>
            )}
          </div>
          <Badge
            variant={isError ? "destructive" : isComplete ? "default" : "secondary"}
          >
            {isError ? "Error" : isComplete ? "Done" : `${Math.round(progress)}%`}
          </Badge>
        </div>

        {/* Progress bar */}
        {!isError && (
          <Progress value={progress} className="h-2.5" />
        )}

        {/* Stats */}
        {status && (status.total_pairs || status.candidate_pairs || status.blocking_rules_used) && (
          <div className="grid gap-3 sm:grid-cols-3">
            {status.total_pairs != null && (
              <div className="rounded-md border px-3 py-2">
                <p className="text-xs text-muted-foreground">
                  Total possible pairs
                </p>
                <p className="text-lg font-semibold">
                  {status.total_pairs.toLocaleString()}
                </p>
              </div>
            )}
            {status.candidate_pairs != null && (
              <div className="rounded-md border px-3 py-2">
                <p className="text-xs text-muted-foreground">
                  Candidate pairs after blocking
                </p>
                <p className="text-lg font-semibold">
                  {status.candidate_pairs.toLocaleString()}
                </p>
              </div>
            )}
            {status.blocking_rules_used != null && (
              <div className="rounded-md border px-3 py-2">
                <p className="text-xs text-muted-foreground">
                  Blocking rules used
                </p>
                <p className="text-lg font-semibold">
                  {status.blocking_rules_used}
                </p>
              </div>
            )}
          </div>
        )}

        {/* Reduction summary */}
        {status?.total_pairs != null && status?.candidate_pairs != null && status.total_pairs > 0 && (
          <p className="text-sm text-muted-foreground">
            Blocking reduced{" "}
            <span className="font-medium text-foreground">
              {status.total_pairs.toLocaleString()}
            </span>{" "}
            potential comparisons to{" "}
            <span className="font-medium text-foreground">
              {status.candidate_pairs.toLocaleString()}
            </span>{" "}
            candidate pairs
            {status.blocking_rules_used != null && (
              <>
                {" "}
                using{" "}
                <span className="font-medium text-foreground">
                  {status.blocking_rules_used}
                </span>{" "}
                blocking {status.blocking_rules_used === 1 ? "rule" : "rules"}
              </>
            )}
            {" "}
            ({((1 - status.candidate_pairs / status.total_pairs) * 100).toFixed(1)}%
            reduction).
          </p>
        )}

        {/* Error detail */}
        {isError && status?.message && (
          <div className="rounded-md border border-destructive/30 bg-destructive/5 px-4 py-3">
            <p className="text-sm text-destructive">{status.message}</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
