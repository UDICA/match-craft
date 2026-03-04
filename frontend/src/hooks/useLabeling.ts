import { useCallback, useMemo, useState } from "react";
import type { LabelSubmission, PairForReview } from "@/types";
import { getLabelingSet, submitLabels } from "@/services/api";
import { useAppStore } from "./useAppStore";

/**
 * Hook for the Phase 1 labeling workflow.
 *
 * Fetches the curated labeling set (stratified across high-confidence
 * matches, non-matches, and uncertain pairs), tracks the user's labels
 * locally, and batch-submits them to the backend.
 */
export function useLabeling() {
  const datasetId = useAppStore((s) => s.datasetId);
  const setError = useAppStore((s) => s.setError);

  const [pairs, setPairs] = useState<PairForReview[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [labels, setLabels] = useState<LabelSubmission[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setLocalError] = useState<string | null>(null);

  /** How far through the labeling set the user has progressed. */
  const progress = useMemo(
    () => ({
      current: currentIndex,
      total: pairs.length,
      labeled: labels.length,
    }),
    [currentIndex, pairs.length, labels.length],
  );

  /** The pair currently shown in the review UI. */
  const currentPair = useMemo(
    () => (currentIndex < pairs.length ? pairs[currentIndex] : null),
    [pairs, currentIndex],
  );

  /** Fetch the labeling set from the backend. */
  const fetchPairs = useCallback(async () => {
    if (datasetId === null) return;

    setLoading(true);
    setLocalError(null);

    try {
      const data = await getLabelingSet(datasetId);
      setPairs(data);
      setCurrentIndex(0);
      setLabels([]);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Failed to fetch labeling set.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, setError]);

  /**
   * Record a label for a specific pair and advance to the next one.
   * Labels accumulate locally until submitAll() is called.
   */
  const submitLabel = useCallback(
    (pairId: number, label: "match" | "non_match") => {
      setLabels((prev) => {
        // Replace if the pair was already labeled (user went back).
        const without = prev.filter((l) => l.pair_id !== pairId);
        return [...without, { pair_id: pairId, label }];
      });
      setCurrentIndex((i) => Math.min(i + 1, pairs.length));
    },
    [pairs.length],
  );

  /** Skip the current pair without labeling it. */
  const skip = useCallback(() => {
    setCurrentIndex((i) => Math.min(i + 1, pairs.length));
  }, [pairs.length]);

  /** Batch-submit all accumulated labels to the backend. */
  const submitAll = useCallback(async () => {
    if (datasetId === null || labels.length === 0) return;

    setLoading(true);
    setLocalError(null);

    try {
      await submitLabels(datasetId, labels);
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Failed to submit labels.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, labels, setError]);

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
