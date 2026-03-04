import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAppStore } from "@/hooks/useAppStore";

export function Header() {
  const reset = useAppStore((s) => s.reset);
  const datasetId = useAppStore((s) => s.datasetId);

  return (
    <header className="flex items-center justify-between border-b px-6 py-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-bold tracking-tight">MatchCraft</h1>
        <span className="hidden text-sm text-muted-foreground sm:inline">
          Record Deduplication
        </span>
      </div>

      {datasetId !== null && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            if (window.confirm("Start over? All progress will be lost.")) {
              reset();
            }
          }}
        >
          <RotateCcw className="mr-1.5 size-3.5" />
          Reset
        </Button>
      )}
    </header>
  );
}
