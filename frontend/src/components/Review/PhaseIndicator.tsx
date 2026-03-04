import { Badge } from "@/components/ui/badge";

interface PhaseIndicatorProps {
  /** Current phase context for the review session. */
  phase: "labeling" | "review";
}

const PHASE_CONFIG = {
  labeling: {
    label: "Phase 1 \u2014 Initial Labeling",
    className: "border-possible bg-possible/10 text-possible",
  },
  review: {
    label: "Phase 3 \u2014 Review Uncertain Pairs",
    className: "border-primary bg-primary/10 text-primary",
  },
} as const;

/**
 * Badge indicating which phase of the matching workflow the user is
 * currently reviewing pairs in. Phase 1 is the initial labeling set
 * selected by Fellegi-Sunter; Phase 3 is the post-model review of
 * remaining uncertain pairs.
 */
export function PhaseIndicator({ phase }: PhaseIndicatorProps) {
  const config = PHASE_CONFIG[phase];

  return (
    <Badge variant="outline" className={config.className}>
      {config.label}
    </Badge>
  );
}
