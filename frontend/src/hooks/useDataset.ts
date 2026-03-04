import { useCallback, useState } from "react";
import { uploadDataset } from "@/services/api";
import { useAppStore } from "./useAppStore";

/**
 * Hook for dataset upload and profiling.
 *
 * Wraps the upload API call and synchronises the result with the global
 * app store so every downstream component has access to the dataset
 * metadata and column profiles.
 */
export function useDataset() {
  const dataset = useAppStore((s) => s.dataset);
  const setDataset = useAppStore((s) => s.setDataset);
  const setStep = useAppStore((s) => s.setStep);
  const setError = useAppStore((s) => s.setError);

  const [loading, setLoading] = useState(false);
  const [error, setLocalError] = useState<string | null>(null);

  const upload = useCallback(
    async (file: File) => {
      setLoading(true);
      setLocalError(null);
      setError(null);

      try {
        const response = await uploadDataset(file);

        if (!response.validation.is_valid) {
          const msg = response.validation.warnings.length > 0
            ? response.validation.warnings.join("; ")
            : "The uploaded file did not pass validation.";
          setLocalError(msg);
          setError(msg);
          return;
        }

        setDataset(response);
        setStep("configure");
      } catch (err) {
        const msg =
          err instanceof Error ? err.message : "Failed to upload dataset.";
        setLocalError(msg);
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [setDataset, setStep, setError],
  );

  return { dataset, upload, loading, error };
}
