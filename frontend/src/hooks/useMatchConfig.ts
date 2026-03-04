import { useCallback, useState } from "react";
import type { BlockingRule, ColumnConfig } from "@/types";
import { configure } from "@/services/api";
import { useAppStore } from "./useAppStore";

/**
 * Hook for building and submitting the match configuration.
 *
 * Maintains local editable state for column configs and blocking rules,
 * then sends the finalised configuration to the backend.
 */
export function useMatchConfig() {
  const datasetId = useAppStore((s) => s.datasetId);
  const setConfig = useAppStore((s) => s.setConfig);
  const setStep = useAppStore((s) => s.setStep);
  const setError = useAppStore((s) => s.setError);

  const [columns, setColumns] = useState<ColumnConfig[]>([]);
  const [blockingRules, setBlockingRules] = useState<BlockingRule[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setLocalError] = useState<string | null>(null);

  /* ---- Column operations ---- */

  const addColumn = useCallback((col: ColumnConfig) => {
    setColumns((prev) => [...prev, col]);
  }, []);

  const removeColumn = useCallback((columnName: string) => {
    setColumns((prev) => prev.filter((c) => c.column !== columnName));
  }, []);

  const updateColumn = useCallback(
    (columnName: string, update: Partial<ColumnConfig>) => {
      setColumns((prev) =>
        prev.map((c) =>
          c.column === columnName ? { ...c, ...update } : c,
        ),
      );
    },
    [],
  );

  /* ---- Blocking rule operations ---- */

  const addBlockingRule = useCallback((rule: BlockingRule) => {
    setBlockingRules((prev) => [...prev, rule]);
  }, []);

  const removeBlockingRule = useCallback((index: number) => {
    setBlockingRules((prev) => prev.filter((_, i) => i !== index));
  }, []);

  /* ---- Submit ---- */

  const submit = useCallback(async () => {
    if (datasetId === null) {
      const msg = "No dataset loaded. Upload a file first.";
      setLocalError(msg);
      setError(msg);
      return;
    }

    if (columns.length === 0) {
      const msg = "Select at least one column for matching.";
      setLocalError(msg);
      setError(msg);
      return;
    }

    setLoading(true);
    setLocalError(null);
    setError(null);

    try {
      const response = await configure(datasetId, {
        columns,
        blocking_rules: blockingRules.length > 0 ? blockingRules : undefined,
      });

      setConfig(response);
      setStep("processing");
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Failed to save match configuration.";
      setLocalError(msg);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId, columns, blockingRules, setConfig, setStep, setError]);

  return {
    columns,
    blockingRules,
    addColumn,
    removeColumn,
    updateColumn,
    addBlockingRule,
    removeBlockingRule,
    submit,
    loading,
    error,
  };
}
