import { useCallback, useState } from "react";
import type { Cluster, GoldenRecord } from "@/types";
import {
  getClusters,
  getGoldenRecords,
  getResults,
} from "@/services/api";
import { useAppStore } from "./useAppStore";

/**
 * Hook for fetching and exposing results, clusters, and golden records.
 *
 * Pulls the results summary into the global store (so other components
 * like the score distribution chart can read it) while keeping clusters
 * and golden records in local state (they're only needed by the
 * cluster/golden-record views).
 */
export function useResults() {
  const datasetId = useAppStore((s) => s.datasetId);
  const results = useAppStore((s) => s.results);
  const setResults = useAppStore((s) => s.setResults);
  const setError = useAppStore((s) => s.setError);

  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [goldenRecords, setGoldenRecords] = useState<GoldenRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setLocalError] = useState<string | null>(null);

  /** Fetch the aggregate results summary (counts, distributions). */
  const fetch = useCallback(async () => {
    if (datasetId === null) return;

    setLoading(true);
    setLocalError(null);

    try {
      const data = await getResults(datasetId);
      setResults(data);
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Failed to fetch results.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, setResults, setError]);

  /** Fetch duplicate clusters. */
  const fetchClusters = useCallback(async () => {
    if (datasetId === null) return;

    setLoading(true);
    setLocalError(null);

    try {
      const data = await getClusters(datasetId);
      setClusters(data);
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Failed to fetch clusters.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, setError]);

  /** Fetch golden record suggestions for all clusters. */
  const fetchGoldenRecords = useCallback(async () => {
    if (datasetId === null) return;

    setLoading(true);
    setLocalError(null);

    try {
      const data = await getGoldenRecords(datasetId);
      setGoldenRecords(data);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Failed to fetch golden records.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, setError]);

  return {
    results,
    clusters,
    goldenRecords,
    fetch,
    fetchClusters,
    fetchGoldenRecords,
    loading,
    error,
  };
}
