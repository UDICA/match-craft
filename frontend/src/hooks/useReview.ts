import { useCallback, useEffect, useMemo, useState } from "react";
import type { LabelSubmission, PairForReview } from "@/types";
import { getReviewPairs, submitReviews } from "@/services/api";
import { useAppStore } from "./useAppStore";

/**
 * Hook for Phase 3 iterative review of uncertain pairs.
 *
 * Similar to useLabeling but targets post-model uncertain pairs and
 * registers keyboard shortcuts for rapid review:
 *   "s"          -> label current pair as match
 *   "d"          -> label current pair as non_match
 *   ArrowRight   -> skip without labeling
 */
export function useReview() {
  const datasetId = useAppStore((s) => s.datasetId);
  const setError = useAppStore((s) => s.setError);

  const [pairs, setPairs] = useState<PairForReview[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [labels, setLabels] = useState<LabelSubmission[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setLocalError] = useState<string | null>(null);

  const progress = useMemo(
    () => ({
      current: currentIndex,
      total: pairs.length,
      labeled: labels.length,
    }),
    [currentIndex, pairs.length, labels.length],
  );

  const currentPair = useMemo(
    () => (currentIndex < pairs.length ? pairs[currentIndex] : null),
    [pairs, currentIndex],
  );

  /* ---- Data fetching ---- */

  const fetchPairs = useCallback(async () => {
    if (datasetId === null) return;

    setLoading(true);
    setLocalError(null);

    try {
      const data = await getReviewPairs(datasetId);
      setPairs(data);
      setCurrentIndex(0);
      setLabels([]);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Failed to fetch review pairs.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, setError]);

  /* ---- Labeling actions ---- */

  const submitLabel = useCallback(
    (pairId: number, label: "match" | "non_match") => {
      setLabels((prev) => {
        const without = prev.filter((l) => l.pair_id !== pairId);
        return [...without, { pair_id: pairId, label }];
      });
      setCurrentIndex((i) => Math.min(i + 1, pairs.length));
    },
    [pairs.length],
  );

  const skip = useCallback(() => {
    setCurrentIndex((i) => Math.min(i + 1, pairs.length));
  }, [pairs.length]);

  const submitAll = useCallback(async () => {
    if (datasetId === null || labels.length === 0) return;

    setLoading(true);
    setLocalError(null);

    try {
      await submitReviews(datasetId, labels);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Failed to submit review decisions.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, labels, setError]);

  /* ---- Keyboard shortcuts ---- */

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      // Don't capture keystrokes when the user is typing in an input.
      const tag = (e.target as HTMLElement).tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      if (currentPair === null) return;

      switch (e.key) {
        case "s": {
          e.preventDefault();
          submitLabel(currentPair.pair_id, "match");
          break;
        }
        case "d": {
          e.preventDefault();
          submitLabel(currentPair.pair_id, "non_match");
          break;
        }
        case "ArrowRight": {
          e.preventDefault();
          skip();
          break;
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [currentPair, submitLabel, skip]);

  return {
    pairs,
    currentPair,
    currentIndex,
    labels,
    progress,
    fetchPairs,
    submitLabel,
    skip,
    submitAll,
    loading,
    error,
  };
}
