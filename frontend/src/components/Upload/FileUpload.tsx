import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, FileSpreadsheet, Loader2, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { uploadDataset } from "@/services/api";
import { useAppStore } from "@/hooks/useAppStore";

const ACCEPTED_TYPES: Record<string, string[]> = {
  "text/csv": [".csv"],
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [
    ".xlsx",
  ],
  "application/vnd.ms-excel": [".xls"],
};

export function FileUpload() {
  const setDataset = useAppStore((s) => s.setDataset);
  const setStep = useAppStore((s) => s.setStep);
  const dataset = useAppStore((s) => s.dataset);

  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onDrop = useCallback(
    async (accepted: File[]) => {
      const file = accepted[0];
      if (!file) return;

      setError(null);
      setUploading(true);

      try {
        const response = await uploadDataset(file);
        setDataset(response);
        setStep("configure");
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Upload failed. Try again."
        );
      } finally {
        setUploading(false);
      }
    },
    [setDataset, setStep]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    multiple: false,
    disabled: uploading,
  });

  /* Already uploaded — show summary */
  if (dataset) {
    return (
      <div className="flex items-center gap-3 rounded-lg border bg-muted/30 p-4">
        <FileSpreadsheet className="size-5 text-primary" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{dataset.filename}</p>
          <p className="text-xs text-muted-foreground">
            {dataset.row_count.toLocaleString()} rows &middot;{" "}
            {dataset.column_count} columns
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div
        {...getRootProps()}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed p-10 text-center transition-colors",
          isDragActive
            ? "border-primary bg-primary/5"
            : "border-muted-foreground/25 hover:border-primary/50 hover:bg-muted/30",
          uploading && "pointer-events-none opacity-60"
        )}
      >
        <input {...getInputProps()} />

        {uploading ? (
          <>
            <Loader2 className="mb-3 size-8 animate-spin text-primary" />
            <p className="text-sm font-medium">Uploading...</p>
          </>
        ) : (
          <>
            <Upload className="mb-3 size-8 text-muted-foreground" />
            <p className="text-sm font-medium">
              {isDragActive
                ? "Drop file here"
                : "Drag and drop a CSV or Excel file"}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              or click to browse &middot; .csv, .xlsx up to 5,000 rows
            </p>
          </>
        )}
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-md border border-destructive/50 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
