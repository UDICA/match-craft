import { Files, FileSearch } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";

type MatchMode = "dedup" | "crossmatch";

interface ModeSelectorProps {
  mode: MatchMode;
  onModeChange: (mode: MatchMode) => void;
}

interface ModeOption {
  key: MatchMode;
  icon: React.ElementType;
  title: string;
  description: string;
}

const MODES: ModeOption[] = [
  {
    key: "dedup",
    icon: FileSearch,
    title: "Deduplication",
    description:
      "Find duplicate records within a single dataset.",
  },
  {
    key: "crossmatch",
    icon: Files,
    title: "Cross-matching",
    description:
      "Match records across two different datasets or sources.",
  },
];

export function ModeSelector({ mode, onModeChange }: ModeSelectorProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {MODES.map((opt) => {
        const active = mode === opt.key;
        const Icon = opt.icon;

        return (
          <button
            key={opt.key}
            type="button"
            onClick={() => onModeChange(opt.key)}
            className="text-left"
          >
            <Card
              className={cn(
                "cursor-pointer transition-colors",
                active
                  ? "border-primary ring-2 ring-primary/20"
                  : "hover:border-primary/40"
              )}
            >
              <CardHeader>
                <div className="mb-2 flex items-center gap-2">
                  <Icon
                    className={cn(
                      "size-5",
                      active ? "text-primary" : "text-muted-foreground"
                    )}
                  />
                  <CardTitle
                    className={cn(
                      "text-base",
                      active && "text-primary"
                    )}
                  >
                    {opt.title}
                  </CardTitle>
                </div>
                <CardDescription>{opt.description}</CardDescription>
              </CardHeader>
            </Card>
          </button>
        );
      })}
    </div>
  );
}
