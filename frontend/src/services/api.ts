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

export async function getResults(datasetId: number) {
  return request<ResultsSummary>(`/datasets/${datasetId}/results`);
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
