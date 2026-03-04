import { create } from "zustand";
import type {
  DatasetUploadResponse,
  MatchConfigResponse,
  ProcessingStatus,
  ResultsSummary,
  TrainingResult,
  WorkflowStep,
} from "@/types";

interface AppState {
  /** Currently loaded dataset ID. */
  datasetId: number | null;
  /** Full dataset upload response including profiles and validation. */
  dataset: DatasetUploadResponse | null;
  /** Active workflow step. */
  currentStep: WorkflowStep;
  /** Saved match configuration from the backend. */
  config: MatchConfigResponse | null;
  /** Live processing status during Phase 1 execution. */
  processingStatus: ProcessingStatus | null;
  /** Result from the most recent model training run. */
  trainingResult: TrainingResult | null;
  /** Aggregate results summary (match/non-match/possible counts, distributions). */
  results: ResultsSummary | null;
  /** User-facing error message, if any. */
  error: string | null;
  /** Whether a global async operation is in progress. */
  loading: boolean;
}

interface AppActions {
  setDataset: (dataset: DatasetUploadResponse) => void;
  setStep: (step: WorkflowStep) => void;
  setConfig: (config: MatchConfigResponse) => void;
  setProcessingStatus: (status: ProcessingStatus | null) => void;
  setTrainingResult: (result: TrainingResult) => void;
  setResults: (results: ResultsSummary) => void;
  setError: (error: string | null) => void;
  setLoading: (loading: boolean) => void;
  /** Reset everything back to initial state (e.g. starting a new session). */
  reset: () => void;
}

const initialState: AppState = {
  datasetId: null,
  dataset: null,
  currentStep: "upload",
  config: null,
  processingStatus: null,
  trainingResult: null,
  results: null,
  error: null,
  loading: false,
};

export const useAppStore = create<AppState & AppActions>()((set) => ({
  ...initialState,

  setDataset: (dataset) =>
    set({ dataset, datasetId: dataset.dataset_id, error: null }),

  setStep: (step) => set({ currentStep: step }),

  setConfig: (config) => set({ config, error: null }),

  setProcessingStatus: (status) => set({ processingStatus: status }),

  setTrainingResult: (result) =>
    set({ trainingResult: result, error: null }),

  setResults: (results) => set({ results, error: null }),

  setError: (error) => set({ error, loading: false }),

  setLoading: (loading) => set({ loading }),

  reset: () => set(initialState),
}));
