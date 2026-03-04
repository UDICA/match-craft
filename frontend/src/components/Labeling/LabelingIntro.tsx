import { ArrowRight, Target, Users, HelpCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface LabelingIntroProps {
  /** Number of pairs in the labeling set. */
  pairCount: number;
  /** Called when the user is ready to start labeling. */
  onStart: () => void;
}

/**
 * Introductory card shown before the user starts labeling pairs. Explains
 * what the labeling set contains, why it matters, and what the user needs
 * to do. Keeps the explanation brief and non-technical.
 */
export function LabelingIntro({ pairCount, onStart }: LabelingIntroProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          Review Pairs to Train the Model
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <p className="text-sm leading-relaxed text-muted-foreground">
          We&apos;ve selected{" "}
          <span className="font-semibold text-foreground">{pairCount}</span>{" "}
          pairs for you to review &mdash; a mix of likely matches, likely
          non-matches, and borderline cases. Your labels will train a supervised
          model that learns the specific patterns in your data.
        </p>

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="flex items-start gap-2.5 rounded-md border px-3 py-2.5">
            <Users className="mt-0.5 size-4 shrink-0 text-green-600" />
            <div>
              <p className="text-sm font-medium">Likely matches</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Records that look like the same entity. Confirm or reject them.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-md border px-3 py-2.5">
            <Target className="mt-0.5 size-4 shrink-0 text-red-500" />
            <div>
              <p className="text-sm font-medium">Likely non-matches</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Records that are probably different. Confirm or flag any
                surprises.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-md border px-3 py-2.5">
            <HelpCircle className="mt-0.5 size-4 shrink-0 text-amber-500" />
            <div>
              <p className="text-sm font-medium">Borderline cases</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                The ambiguous pairs where your judgment adds the most value.
              </p>
            </div>
          </div>
        </div>

        <p className="text-xs leading-relaxed text-muted-foreground">
          For each pair, you&apos;ll see the two records side by side with
          fields color-coded by similarity. Mark each pair as &ldquo;Same
          Entity&rdquo; or &ldquo;Different Entities&rdquo;. You can also skip
          pairs you&apos;re unsure about. This typically takes 5&ndash;10
          minutes.
        </p>

        <Button onClick={onStart} className="w-full sm:w-auto">
          Start Labeling
          <ArrowRight className="ml-1.5 size-3.5" />
        </Button>
      </CardContent>
    </Card>
  );
}
