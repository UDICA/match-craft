import {
  Upload,
  Settings,
  Loader,
  Tags,
  GraduationCap,
  BarChart3,
  Search,
  Network,
  Star,
  Download,
  Check,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/hooks/useAppStore";
import type { WorkflowStep } from "@/types";

interface StepDefinition {
  key: WorkflowStep;
  label: string;
  icon: React.ElementType;
}

const STEPS: StepDefinition[] = [
  { key: "upload", label: "Upload", icon: Upload },
  { key: "configure", label: "Configure", icon: Settings },
  { key: "processing", label: "Processing", icon: Loader },
  { key: "labeling", label: "Labeling", icon: Tags },
  { key: "training", label: "Training", icon: GraduationCap },
  { key: "results", label: "Results", icon: BarChart3 },
  { key: "review", label: "Review", icon: Search },
  { key: "clusters", label: "Clusters", icon: Network },
  { key: "golden", label: "Golden Records", icon: Star },
  { key: "export", label: "Export", icon: Download },
];

/** Returns the numeric index of a workflow step. */
function stepIndex(step: WorkflowStep): number {
  return STEPS.findIndex((s) => s.key === step);
}

export function Sidebar() {
  const currentStep = useAppStore((s) => s.currentStep);
  const setStep = useAppStore((s) => s.setStep);
  const currentIdx = stepIndex(currentStep);

  return (
    <aside className="hidden w-56 shrink-0 border-r bg-muted/30 md:block">
      <nav className="flex flex-col gap-1 p-4" aria-label="Workflow steps">
        {STEPS.map((step, idx) => {
          const isPast = idx < currentIdx;
          const isCurrent = idx === currentIdx;
          const isFuture = idx > currentIdx;
          const Icon = step.icon;

          return (
            <button
              key={step.key}
              type="button"
              disabled={isFuture}
              onClick={() => {
                if (isPast) setStep(step.key);
              }}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                isCurrent &&
                  "bg-primary/10 text-primary",
                isPast &&
                  "cursor-pointer text-foreground hover:bg-muted",
                isFuture &&
                  "cursor-not-allowed text-muted-foreground/50"
              )}
            >
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full border text-xs",
                  isCurrent &&
                    "border-primary bg-primary text-primary-foreground",
                  isPast &&
                    "border-primary/60 bg-primary/10 text-primary",
                  isFuture && "border-muted-foreground/30"
                )}
              >
                {isPast ? (
                  <Check className="size-3.5" />
                ) : (
                  <Icon className="size-3.5" />
                )}
              </span>
              {step.label}
            </button>
          );
        })}
      </nav>
    </aside>
  );
}
