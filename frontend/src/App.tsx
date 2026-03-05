import { useCallback, useEffect, useState } from "react";
import { Header } from "@/components/Layout/Header";
import { Sidebar } from "@/components/Layout/Sidebar";
import { Footer } from "@/components/Layout/Footer";
import { FileUpload } from "@/components/Upload/FileUpload";
import { ColumnProfile } from "@/components/Upload/ColumnProfile";
import { MatchConfig } from "@/components/Configuration/MatchConfig";
import { ProgressView } from "@/components/Processing/ProgressView";
import { LabelingIntro } from "@/components/Labeling/LabelingIntro";
import { LabelingProgress } from "@/components/Labeling/LabelingProgress";
import { ReviewQueue } from "@/components/Review/ReviewQueue";
import { PhaseIndicator } from "@/components/Review/PhaseIndicator";
import { ResultsSummary } from "@/components/Results/ResultsSummary";
import { ScoreDistribution } from "@/components/Results/ScoreDistribution";
import { FeatureImportance } from "@/components/Results/FeatureImportance";
import { ClusterList } from "@/components/Results/ClusterList";
import { ThresholdControls } from "@/components/Results/ThresholdControls";
import { GoldenRecordEditor } from "@/components/Golden/GoldenRecordEditor";
import { ExportPanel } from "@/components/Export/ExportPanel";
import { useAppStore } from "@/hooks/useAppStore";
import {
  getLabelingSet,
  getResults,
  getReviewPairs,
  submitLabels,
  submitReviews,
  trainModel,
  retrainModel,
  getClusters,
  getGoldenRecords,
  updateGoldenRecord,
} from "@/services/api";
import type {
  Cluster,
  GoldenRecord,
  LabelSubmission,
  PairForReview,
  ResultsSummary as ResultsSummaryType,
  TrainingResult,
} from "@/types";

export default function App() {
  const {
    datasetId,
    dataset,
    currentStep,
    setStep,
    trainingResult,
    setTrainingResult,
    setResults,
    setError,
  } = useAppStore();

  /* ---- Labeling state ---- */
  const [labelingPairs, setLabelingPairs] = useState<PairForReview[]>([]);
  const [labels, setLabels] = useState<LabelSubmission[]>([]);
  const [labelingStarted, setLabelingStarted] = useState(false);

  /* ---- Review state ---- */
  const [reviewPairs, setReviewPairs] = useState<PairForReview[]>([]);
  const [reviewLabels, setReviewLabels] = useState<LabelSubmission[]>([]);

  /* ---- Results state ---- */
  const [results, setLocalResults] = useState<ResultsSummaryType | null>(null);
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [goldenRecords, setGoldenRecords] = useState<GoldenRecord[]>([]);
  const [_selectedCluster, setSelectedCluster] = useState<number | null>(null);

  /* ---- Training state ---- */
  const [training, setTraining] = useState(false);

  /* ---- Threshold state ---- */
  const [matchThreshold, setMatchThreshold] = useState(0.7);
  const [nonMatchThreshold, setNonMatchThreshold] = useState(0.3);

  /* ---- Fetch labeling set when entering labeling step ---- */
  useEffect(() => {
    if (currentStep === "labeling" && datasetId && labelingPairs.length === 0) {
      getLabelingSet(datasetId)
        .then(setLabelingPairs)
        .catch((e) => setError(e.message));
    }
  }, [currentStep, datasetId, labelingPairs.length, setError]);

  /* ---- Fetch results when entering results step ---- */
  useEffect(() => {
    if (currentStep === "results" && datasetId) {
      getResults(datasetId)
        .then((r) => {
          setLocalResults(r);
          setResults(r);
        })
        .catch((e) => setError(e.message));
    }
  }, [currentStep, datasetId, setResults, setError]);

  /* ---- Fetch review pairs ---- */
  useEffect(() => {
    if (currentStep === "review" && datasetId && reviewPairs.length === 0) {
      getReviewPairs(datasetId)
        .then(setReviewPairs)
        .catch((e) => setError(e.message));
    }
  }, [currentStep, datasetId, reviewPairs.length, setError]);

  /* ---- Fetch clusters ---- */
  useEffect(() => {
    if (currentStep === "clusters" && datasetId && clusters.length === 0) {
      getClusters(datasetId)
        .then(setClusters)
        .catch((e) => setError(e.message));
    }
  }, [currentStep, datasetId, clusters.length, setError]);

  /* ---- Fetch golden records ---- */
  useEffect(() => {
    if (currentStep === "golden" && datasetId && goldenRecords.length === 0) {
      getGoldenRecords(datasetId)
        .then(setGoldenRecords)
        .catch((e) => setError(e.message));
    }
  }, [currentStep, datasetId, goldenRecords.length, setError]);

  const handleLabel = useCallback(
    (pairId: number, label: "match" | "non_match") => {
      setLabels((prev) => [...prev, { pair_id: pairId, label }]);
    },
    [],
  );

  const handleLabelingComplete = useCallback(async () => {
    if (!datasetId) return;
    try {
      await submitLabels(datasetId, labels);
      setStep("training");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to submit labels");
    }
  }, [datasetId, labels, setStep, setError]);

  const handleTrain = useCallback(async () => {
    if (!datasetId) return;
    setTraining(true);
    try {
      const result: TrainingResult = await trainModel(datasetId);
      setTrainingResult(result);
      setStep("results");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Training failed");
    } finally {
      setTraining(false);
    }
  }, [datasetId, setTrainingResult, setStep, setError]);

  const handleReviewLabel = useCallback(
    (pairId: number, label: "match" | "non_match") => {
      setReviewLabels((prev) => [...prev, { pair_id: pairId, label }]);
    },
    [],
  );

  const handleReviewComplete = useCallback(async () => {
    if (!datasetId) return;
    try {
      await submitReviews(datasetId, reviewLabels);
      const result = await retrainModel(datasetId);
      setTrainingResult(result);
      setStep("results");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Review submission failed");
    }
  }, [datasetId, reviewLabels, setTrainingResult, setStep, setError]);

  const handleGoldenOverride = useCallback(
    async (clusterId: number, field: string, value: unknown) => {
      if (!datasetId) return;
      try {
        const updated = await updateGoldenRecord(datasetId, clusterId, {
          [field]: value,
        });
        setGoldenRecords((prev) =>
          prev.map((g) => (g.cluster_id === clusterId ? updated : g)),
        );
      } catch (e) {
        setError(
          e instanceof Error ? e.message : "Failed to update golden record",
        );
      }
    },
    [datasetId, setError],
  );

  const matchCount = labels.filter((l) => l.label === "match").length;
  const nonMatchCount = labels.filter((l) => l.label === "non_match").length;

  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-6">
          {/* Upload */}
          {currentStep === "upload" && (
            <div className="mx-auto max-w-3xl space-y-6">
              <h2 className="text-2xl font-semibold">Upload Dataset</h2>
              <FileUpload />
              {dataset && (
                <>
                  <ColumnProfile
                    profiles={dataset.profiles}
                    onTypeChange={() => {}}
                  />
                  <button
                    onClick={() => setStep("configure")}
                    className="rounded-md bg-primary px-4 py-2 text-primary-foreground"
                  >
                    Continue to Configuration
                  </button>
                </>
              )}
            </div>
          )}

          {/* Configure */}
          {currentStep === "configure" && <MatchConfig />}

          {/* Processing */}
          {currentStep === "processing" && <ProgressView />}

          {/* Labeling */}
          {currentStep === "labeling" && (
            <div className="mx-auto max-w-4xl space-y-6">
              <PhaseIndicator phase="labeling" />
              {!labelingStarted ? (
                <LabelingIntro
                  pairCount={labelingPairs.length}
                  onStart={() => setLabelingStarted(true)}
                />
              ) : (
                <>
                  <LabelingProgress
                    total={labelingPairs.length}
                    labeled={labels.length}
                    matches={matchCount}
                    nonMatches={nonMatchCount}
                  />
                  <ReviewQueue
                    pairs={labelingPairs}
                    onLabel={handleLabel}
                    onSkip={() => {}}
                    onComplete={handleLabelingComplete}
                  />
                </>
              )}
            </div>
          )}

          {/* Training */}
          {currentStep === "training" && (
            <div className="mx-auto max-w-2xl space-y-6 text-center">
              <h2 className="text-2xl font-semibold">Train Model</h2>
              <p className="text-muted-foreground">
                {labels.length} labeled pairs ready for training.
              </p>
              <button
                onClick={handleTrain}
                disabled={training}
                className="rounded-md bg-primary px-6 py-3 text-primary-foreground disabled:opacity-50"
              >
                {training ? "Training..." : "Train Supervised Model"}
              </button>
            </div>
          )}

          {/* Results */}
          {currentStep === "results" && results && (
            <div className="space-y-6">
              <h2 className="text-2xl font-semibold">Results</h2>
              <ResultsSummary results={results} />
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                {results.model_score_distribution && (
                  <ScoreDistribution
                    distribution={results.model_score_distribution}
                    title="Model Score Distribution"
                  />
                )}
                {(trainingResult?.feature_importance ?? results.feature_importances)?.length && (
                  <FeatureImportance
                    features={trainingResult?.feature_importance ?? results.feature_importances ?? []}
                  />
                )}
              </div>
              <ThresholdControls
                matchThreshold={matchThreshold}
                nonMatchThreshold={nonMatchThreshold}
                onChange={(upper, lower) => {
                  setMatchThreshold(upper);
                  setNonMatchThreshold(lower);
                }}
              />
              <div className="flex gap-4">
                <button
                  onClick={() => setStep("review")}
                  className="rounded-md bg-primary px-4 py-2 text-primary-foreground"
                >
                  Review Uncertain Pairs
                </button>
                <button
                  onClick={() => setStep("clusters")}
                  className="rounded-md border border-border px-4 py-2"
                >
                  View Clusters
                </button>
              </div>
            </div>
          )}

          {/* Review */}
          {currentStep === "review" && (
            <div className="mx-auto max-w-4xl space-y-6">
              <PhaseIndicator phase="review" />
              <ReviewQueue
                pairs={reviewPairs}
                onLabel={handleReviewLabel}
                onSkip={() => {}}
                onComplete={handleReviewComplete}
              />
            </div>
          )}

          {/* Clusters */}
          {currentStep === "clusters" && (
            <div className="space-y-6">
              <h2 className="text-2xl font-semibold">Duplicate Clusters</h2>
              <ClusterList
                clusters={clusters}
                onSelectCluster={(id) => {
                  setSelectedCluster(id);
                  setStep("golden");
                }}
              />
            </div>
          )}

          {/* Golden Records */}
          {currentStep === "golden" && (
            <div className="space-y-6">
              <h2 className="text-2xl font-semibold">Golden Records</h2>
              {goldenRecords.map((gr) => (
                <GoldenRecordEditor
                  key={gr.cluster_id}
                  goldenRecord={gr}
                  records={[]}
                  columns={
                    dataset?.columns ?? Object.keys(gr.golden_record)
                  }
                  onOverride={(field, value) =>
                    handleGoldenOverride(gr.cluster_id, field, value)
                  }
                />
              ))}
              <button
                onClick={() => setStep("export")}
                className="rounded-md bg-primary px-4 py-2 text-primary-foreground"
              >
                Proceed to Export
              </button>
            </div>
          )}

          {/* Export */}
          {currentStep === "export" && datasetId && (
            <ExportPanel datasetId={datasetId} />
          )}
        </main>
      </div>
      <Footer />
    </div>
  );
}
