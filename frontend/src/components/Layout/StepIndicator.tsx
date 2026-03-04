import { Check, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/hooks/useAppStore";
import type { WorkflowStep } from "@/types";

interface BreadcrumbStep {
  key: WorkflowStep;
  label: string;
}

/**
 * Simplified horizontal breadcrumb showing the high-level workflow phases.
 * Detailed step management lives in the Sidebar; this gives a quick
 * at-a-glance progress overview.
 */
const BREADCRUMB_STEPS: BreadcrumbStep[] = [
  { key: "upload", label: "Upload" },
  { key: "configure", label: "Configure" },
  { key: "processing", label: "Phase 1" },
  { key: "labeling", label: "Label" },
  { key: "training", label: "Phase 2" },
  { key: "review", label: "Review" },
  { key: "export", label: "Export" },
];

/** Maps every WorkflowStep to the breadcrumb entry it falls under. */
function breadcrumbIndex(step: WorkflowStep): number {
  const direct = BREADCRUMB_STEPS.findIndex((b) => b.key === step);
  if (direct !== -1) return direct;

  // Steps that don't have their own breadcrumb entry map to their parent.
  const mappings: Partial<Record<WorkflowStep, WorkflowStep>> = {
    results: "training",
    clusters: "review",
    golden: "review",
  };
  const mapped = mappings[step];
  if (mapped) return BREADCRUMB_STEPS.findIndex((b) => b.key === mapped);
  return 0;
}

export function StepIndicator() {
  const currentStep = useAppStore((s) => s.currentStep);
  const activeIdx = breadcrumbIndex(currentStep);

  return (
    <nav
      className="flex flex-wrap items-center gap-1 px-6 py-3 text-sm"
      aria-label="Progress"
    >
      {BREADCRUMB_STEPS.map((step, idx) => {
        const isPast = idx < activeIdx;
        const isCurrent = idx === activeIdx;

        return (
          <span key={step.key} className="flex items-center gap-1">
            {idx > 0 && (
              <ChevronRight className="size-3.5 text-muted-foreground/50" />
            )}

            <span
              className={cn(
                "flex items-center gap-1 rounded-md px-2 py-0.5",
                isCurrent && "font-semibold text-primary",
                isPast && "text-foreground",
                !isCurrent && !isPast && "text-muted-foreground/50"
              )}
            >
              {isPast && (
                <Check className="size-3.5 text-primary" />
              )}
              {step.label}
            </span>
          </span>
        );
      })}
    </nav>
  );
}
