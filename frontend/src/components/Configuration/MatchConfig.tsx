import { useState, useCallback } from "react";
import { Settings2, Play, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAppStore } from "@/hooks/useAppStore";
import { configure, runPhase1 } from "@/services/api";
import { ColumnSelector } from "./ColumnSelector";
import { MethodSelector, getDefaultMethods } from "./MethodSelector";
import { BlockingConfig } from "./BlockingConfig";
import type {
  BlockingRule,
  ColumnConfig,
  ColumnProfile,
  SemanticType,
} from "@/types";

/**
 * Main configuration panel. Orchestrates column selection, per-column
 * method selection, and blocking rule setup. When the user clicks
 * "Start Matching", it posts the configuration to the backend and
 * kicks off Phase 1 processing.
 */
export function MatchConfig() {
  const dataset = useAppStore((s) => s.dataset);
  const datasetId = useAppStore((s) => s.datasetId);
  const setConfig = useAppStore((s) => s.setConfig);
  const setStep = useAppStore((s) => s.setStep);
  const setError = useAppStore((s) => s.setError);
  const loading = useAppStore((s) => s.loading);
  const setLoading = useAppStore((s) => s.setLoading);

  const profiles: ColumnProfile[] = dataset?.profiles ?? [];

  // Selected columns and their method configs
  const [selectedColumns, setSelectedColumns] = useState<string[]>(() =>
    profiles
      .filter((p) =>
        [
          "person_name",
          "company_name",
          "email",
          "phone",
          "street_address",
        ].includes(p.semantic_type)
      )
      .map((p) => p.column_name)
  );

  // Per-column method selections keyed by column name
  const [methodMap, setMethodMap] = useState<Record<string, string[]>>(() => {
    const map: Record<string, string[]> = {};
    for (const p of profiles) {
      map[p.column_name] = getDefaultMethods(p.semantic_type);
    }
    return map;
  });

  // Which column has its method selector expanded
  const [expandedColumn, setExpandedColumn] = useState<string | null>(null);

  // Blocking rules
  const [blockingRules, setBlockingRules] = useState<BlockingRule[]>([]);

  const toggleColumn = useCallback((column: string) => {
    setSelectedColumns((prev) =>
      prev.includes(column)
        ? prev.filter((c) => c !== column)
        : [...prev, column]
    );
  }, []);

  const handleMethodChange = useCallback(
    (column: string, methods: string[]) => {
      setMethodMap((prev) => ({ ...prev, [column]: methods }));
    },
    []
  );

  const handleAddRule = useCallback((rule: BlockingRule) => {
    setBlockingRules((prev) => [...prev, rule]);
  }, []);

  const handleRemoveRule = useCallback((index: number) => {
    setBlockingRules((prev) => prev.filter((_, i) => i !== index));
  }, []);

  /** Look up the semantic type for a column name. */
  function typeOf(column: string): SemanticType {
    return (
      profiles.find((p) => p.column_name === column)?.semantic_type ?? "other"
    );
  }

  /** Build the ColumnConfig array from current state. */
  function buildColumnConfigs(): ColumnConfig[] {
    return selectedColumns.map((col) => ({
      column: col,
      methods: methodMap[col] ?? getDefaultMethods(typeOf(col)),
      semantic_type: typeOf(col),
    }));
  }

  async function handleStartMatching() {
    if (!datasetId || selectedColumns.length === 0) return;

    setLoading(true);
    setError(null);

    try {
      const columnConfigs = buildColumnConfigs();

      const configResponse = await configure(datasetId, {
        columns: columnConfigs,
        blocking_rules: blockingRules.length > 0 ? blockingRules : undefined,
        mode: "dedup",
      });

      setConfig(configResponse);

      // Kick off Phase 1 processing
      await runPhase1(datasetId);

      setStep("processing");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to start matching"
      );
    } finally {
      setLoading(false);
    }
  }

  if (!dataset) return null;

  const hasValidConfig =
    selectedColumns.length > 0 &&
    selectedColumns.every(
      (col) => (methodMap[col]?.length ?? 0) > 0
    );

  return (
    <div className="space-y-6">
      {/* Column selection */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Settings2 className="size-4" />
            Columns to Compare
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ColumnSelector
            profiles={profiles}
            selectedColumns={selectedColumns}
            onToggle={toggleColumn}
          />
        </CardContent>
      </Card>

      {/* Per-column method selection */}
      {selectedColumns.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Similarity Methods</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1">
            <p className="mb-3 text-sm text-muted-foreground">
              Click a column to configure which similarity methods to use. Each
              method produces an independent feature for the model.
            </p>

            {selectedColumns.map((col) => {
              const isExpanded = expandedColumn === col;
              const methods = methodMap[col] ?? [];

              return (
                <div key={col} className="rounded-md border">
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedColumn(isExpanded ? null : col)
                    }
                    className="flex w-full items-center justify-between px-4 py-2.5 text-left text-sm transition-colors hover:bg-muted/40"
                  >
                    <div className="flex items-center gap-2">
                      <ChevronRight
                        className={`size-4 text-muted-foreground transition-transform ${
                          isExpanded ? "rotate-90" : ""
                        }`}
                      />
                      <span className="font-medium">{col}</span>
                      <Badge variant="secondary" className="text-[10px]">
                        {typeOf(col)}
                      </Badge>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {methods.length}{" "}
                      {methods.length === 1 ? "method" : "methods"}
                    </span>
                  </button>

                  {isExpanded && (
                    <div className="border-t px-4 py-3">
                      <MethodSelector
                        column={col}
                        semanticType={typeOf(col)}
                        selectedMethods={methods}
                        onChange={(m) => handleMethodChange(col, m)}
                      />
                    </div>
                  )}
                </div>
              );
            })}
          </CardContent>
        </Card>
      )}

      {/* Blocking rules */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Blocking Rules</CardTitle>
        </CardHeader>
        <CardContent>
          <BlockingConfig
            rules={blockingRules}
            columns={selectedColumns.length > 0 ? selectedColumns : profiles.map((p) => p.column_name)}
            onAdd={handleAddRule}
            onRemove={handleRemoveRule}
          />
        </CardContent>
      </Card>

      {/* Start matching */}
      <div className="flex items-center justify-between rounded-lg border bg-muted/20 px-4 py-3">
        <div className="text-sm text-muted-foreground">
          {selectedColumns.length === 0 ? (
            "Select at least one column to compare."
          ) : !hasValidConfig ? (
            "Every selected column needs at least one similarity method."
          ) : (
            <>
              Comparing{" "}
              <span className="font-medium text-foreground">
                {selectedColumns.length}
              </span>{" "}
              {selectedColumns.length === 1 ? "column" : "columns"} across{" "}
              <span className="font-medium text-foreground">
                {dataset.row_count.toLocaleString()}
              </span>{" "}
              rows.
            </>
          )}
        </div>

        <Button
          onClick={handleStartMatching}
          disabled={!hasValidConfig || loading}
        >
          {loading ? (
            "Starting..."
          ) : (
            <>
              <Play className="mr-1.5 size-3.5" />
              Start Matching
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
