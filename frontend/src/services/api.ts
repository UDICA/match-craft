import type {
  Cluster,
  DatasetUploadResponse,
  ExportType,
  GoldenRecord,
  LabelSubmission,
  MatchConfigRequest,
  MatchConfigResponse,
  PairForReview,
  ProcessingStatus,
  ResultsSummary,
  TrainingResult,
} from "@/types";

const BASE = "/api";

async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

/* ---------- Datasets ---------- */

export async function uploadDataset(file: File): Promise<DatasetUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/datasets/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json() as Promise<DatasetUploadResponse>;
}

export async function getProfile(datasetId: number) {
  return request<DatasetUploadResponse>(`/datasets/${datasetId}/profile`);
}

/* ---------- Configuration ---------- */

export async function configure(
  datasetId: number,
  config: MatchConfigRequest,
): Promise<MatchConfigResponse> {
  return request<MatchConfigResponse>(`/datasets/${datasetId}/configure`, {
    method: "POST",
    body: JSON.stringify(config),
  });
}

/* ---------- Processing ---------- */

export async function runPhase1(datasetId: number) {
  return request<{ status: string }>(`/datasets/${datasetId}/run`, {
    method: "POST",
  });
}

export async function getStatus(datasetId: number) {
  return request<ProcessingStatus>(`/datasets/${datasetId}/status`);
}

/* ---------- Labeling ---------- */

export async function getLabelingSet(datasetId: number) {
  return request<PairForReview[]>(`/datasets/${datasetId}/labeling-set`);
}

export async function submitLabels(
  datasetId: number,
  labels: LabelSubmission[],
) {
  return request<{ submitted: number }>(`/datasets/${datasetId}/labels`, {
    method: "POST",
    body: JSON.stringify({ labels }),
  });
}

/* ---------- Training ---------- */

export async function trainModel(datasetId: number) {
  return request<TrainingResult>(`/datasets/${datasetId}/train`, {
    method: "POST",
  });
}

export async function retrainModel(datasetId: number) {
  return request<TrainingResult>(`/datasets/${datasetId}/retrain`, {
    method: "POST",
  });
}

export async function getResults(datasetId: number): Promise<ResultsSummary> {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const raw: any = await request<unknown>(`/datasets/${datasetId}/results`);

  // Transform backend ScoreDistributionBin[] to frontend {bins, counts}
  const transformDist = (
    bins?: { bin_start: number; bin_end: number; count: number }[],
  ) => {
    if (!bins || bins.length === 0) return undefined;
    return {
      bins: [...bins.map((b) => b.bin_start), bins[bins.length - 1].bin_end],
      counts: bins.map((b) => b.count),
    };
  };

  return {
    total_pairs: raw.total_pairs ?? raw.total_candidate_pairs ?? 0,
    match_count: raw.match_count ?? 0,
    non_match_count: raw.non_match_count ?? 0,
    possible_count: raw.possible_count ?? 0,
    labeled_count: raw.labeled_count ?? 0,
    model_trained: raw.model_trained ?? false,
    fs_score_distribution: transformDist(raw.fs_score_distribution),
    model_score_distribution: transformDist(raw.model_score_distribution),
    feature_importances: raw.feature_importances,
    model_metrics: raw.model_metrics,
    fs_vs_model_changes: raw.fs_vs_model_changes,
  };
}

/* ---------- Review ---------- */

export async function getReviewPairs(datasetId: number) {
  return request<PairForReview[]>(`/datasets/${datasetId}/review`);
}

export async function submitReviews(
  datasetId: number,
  labels: LabelSubmission[],
) {
  return request<{ submitted: number }>(`/datasets/${datasetId}/review`, {
    method: "POST",
    body: JSON.stringify({ labels }),
  });
}

/* ---------- Clusters & Golden Records ---------- */

export async function getClusters(datasetId: number) {
  return request<Cluster[]>(`/datasets/${datasetId}/clusters`);
}

export async function getGoldenRecords(datasetId: number) {
  return request<GoldenRecord[]>(`/datasets/${datasetId}/golden`);
}

export async function updateGoldenRecord(
  datasetId: number,
  clusterId: number,
  overrides: Record<string, unknown>,
) {
  return request<GoldenRecord>(
    `/datasets/${datasetId}/golden/${clusterId}`,
    {
      method: "PUT",
      body: JSON.stringify({ field_overrides: overrides }),
    },
  );
}

/* ---------- Export ---------- */

export function getExportUrl(datasetId: number, type: ExportType): string {
  return `${BASE}/datasets/${datasetId}/export/${type}`;
}
