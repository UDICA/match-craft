import { useState, useEffect, useCallback } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  CardFooter,
} from "@/components/ui/card";
import { PairComparison } from "./PairComparison";
import type { PairForReview } from "@/types";

interface ReviewQueueProps {
  /** Pairs to review. */
  pairs: PairForReview[];
  /** Called when the user labels a pair as match or non_match. */
  onLabel: (pairId: number, label: "match" | "non_match") => void;
  /** Called when the user skips the current pair. */
  onSkip: () => void;
  /** Called when all pairs have been reviewed or skipped. */
  onComplete: () => void;
}

/**
 * Main review interface. Presents one pair at a time with action buttons
 * and keyboard shortcuts for fast labeling. Tracks the current position and
 * auto-advances after each action.
 */
export function ReviewQueue({
  pairs,
  onLabel,
  onSkip,
  onComplete,
}: ReviewQueueProps) {
  const [currentIndex, setCurrentIndex] = useState(0);

  const isComplete = currentIndex >= pairs.length;
  const currentPair = isComplete ? null : pairs[currentIndex];

  const advance = useCallback(() => {
    setCurrentIndex((prev) => {
      const next = prev + 1;
      if (next >= pairs.length) return prev;
      return next;
    });
  }, [pairs.length]);

  const handleSame = useCallback(() => {
    if (!currentPair) return;
    onLabel(currentPair.pair_id, "match");
    if (currentIndex + 1 >= pairs.length) {
      // Let the state update, then signal completion.
      setCurrentIndex(pairs.length);
    } else {
      advance();
    }
  }, [currentPair, currentIndex, pairs.length, onLabel, advance]);

  const handleDifferent = useCallback(() => {
    if (!currentPair) return;
    onLabel(currentPair.pair_id, "non_match");
    if (currentIndex + 1 >= pairs.length) {
      setCurrentIndex(pairs.length);
    } else {
      advance();
    }
  }, [currentPair, currentIndex, pairs.length, onLabel, advance]);

  const handleSkip = useCallback(() => {
    onSkip();
    if (currentIndex + 1 >= pairs.length) {
      setCurrentIndex(pairs.length);
    } else {
      advance();
    }
  }, [currentIndex, pairs.length, onSkip, advance]);

  const handlePrevious = useCallback(() => {
    setCurrentIndex((prev) => Math.max(0, prev - 1));
  }, []);

  // Signal completion when we've reached the end.
  useEffect(() => {
    if (isComplete) {
      onComplete();
    }
  }, [isComplete, onComplete]);

  // Keyboard shortcuts.
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      // Ignore if user is typing in an input.
      if (
        e.target instanceof HTMLInputElement ||
        e.target instanceof HTMLTextAreaElement
      ) {
        return;
      }

      switch (e.key.toLowerCase()) {
        case "s":
          handleSame();
          break;
        case "d":
          handleDifferent();
          break;
        case "arrowright":
          handleSkip();
          break;
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleSame, handleDifferent, handleSkip]);

  if (pairs.length === 0) {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <p className="text-muted-foreground">No pairs to review.</p>
        </CardContent>
      </Card>
    );
  }

  if (isComplete) {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <p className="text-lg font-medium">All pairs reviewed.</p>
          <p className="mt-1 text-sm text-muted-foreground">
            You have reviewed all {pairs.length} pairs in this batch.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-base">
            Pair {currentIndex + 1} of {pairs.length}
          </CardTitle>
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={handlePrevious}
              disabled={currentIndex === 0}
              aria-label="Previous pair"
            >
              <ChevronLeft className="size-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              onClick={handleSkip}
              disabled={isComplete}
              aria-label="Next pair"
            >
              <ChevronRight className="size-4" />
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {currentPair && <PairComparison pair={currentPair} />}
      </CardContent>

      <CardFooter className="flex flex-col gap-3 sm:flex-row sm:justify-between">
        <div className="flex gap-2">
          <Button
            className="bg-match text-white hover:bg-match/90"
            onClick={handleSame}
          >
            Same Entity
          </Button>
          <Button
            className="bg-nonmatch text-white hover:bg-nonmatch/90"
            onClick={handleDifferent}
          >
            Different Entities
          </Button>
          <Button variant="outline" onClick={handleSkip}>
            Skip
          </Button>
        </div>

        <p className="text-xs text-muted-foreground">
          Keyboard: <kbd className="rounded border px-1 font-mono">S</kbd> Same
          &middot; <kbd className="rounded border px-1 font-mono">D</kbd>{" "}
          Different &middot;{" "}
          <kbd className="rounded border px-1 font-mono">&rarr;</kbd> Skip
        </p>
      </CardFooter>
    </Card>
  );
}
