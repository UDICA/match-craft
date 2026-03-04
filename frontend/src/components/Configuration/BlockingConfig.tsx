import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Select, SelectOption } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { BlockingRule } from "@/types";

interface BlockingConfigProps {
  /** Current list of blocking rules. */
  rules: BlockingRule[];
  /** Available column names (from the dataset profile). */
  columns: string[];
  /** Called when a new rule is added. */
  onAdd: (rule: BlockingRule) => void;
  /** Called when a rule is removed by index. */
  onRemove: (index: number) => void;
}

/** Blocking methods and their descriptions. */
const BLOCKING_METHODS: { value: string; label: string; description: string }[] = [
  {
    value: "first_n_chars",
    label: "First N characters",
    description: "Group records sharing the same leading characters",
  },
  {
    value: "exact",
    label: "Exact value",
    description: "Group records with identical values",
  },
  {
    value: "phonetic",
    label: "Phonetic code",
    description: "Group records that sound alike (Soundex)",
  },
];

/**
 * Displays existing blocking rules and provides a form to add new ones.
 * Blocking reduces the number of candidate pairs by grouping records on
 * coarse attributes before pairwise comparison — critical for keeping
 * runtimes manageable.
 */
export function BlockingConfig({
  rules,
  columns,
  onAdd,
  onRemove,
}: BlockingConfigProps) {
  const [showForm, setShowForm] = useState(false);
  const [newColumn, setNewColumn] = useState(columns[0] ?? "");
  const [newMethod, setNewMethod] = useState(BLOCKING_METHODS[0].value);
  const [nChars, setNChars] = useState("3");

  function handleAdd() {
    const params: Record<string, unknown> = {};
    if (newMethod === "first_n_chars") {
      const n = parseInt(nChars, 10);
      params.n = isNaN(n) || n < 1 ? 3 : n;
    }

    onAdd({
      column: newColumn,
      method: newMethod,
      ...(Object.keys(params).length > 0 ? { params } : {}),
    });

    setShowForm(false);
    setNewColumn(columns[0] ?? "");
    setNewMethod(BLOCKING_METHODS[0].value);
    setNChars("3");
  }

  return (
    <div className="space-y-3">
      <div>
        <p className="text-sm text-muted-foreground">
          Blocking rules group records into buckets so only records in the same
          bucket are compared. Without blocking, every pair would need to be
          checked.
        </p>
      </div>

      {/* Existing rules */}
      {rules.length > 0 && (
        <div className="space-y-1.5">
          {rules.map((rule, idx) => (
            <div
              key={`${rule.column}-${rule.method}-${idx}`}
              className="flex items-center justify-between rounded-md border px-3 py-2"
            >
              <div className="flex items-center gap-2 text-sm">
                <Badge variant="outline">{rule.column}</Badge>
                <span className="text-muted-foreground">&rarr;</span>
                <span className="font-medium">
                  {BLOCKING_METHODS.find((m) => m.value === rule.method)?.label ??
                    rule.method}
                </span>
                {rule.params && rule.method === "first_n_chars" && (
                  <span className="text-xs text-muted-foreground">
                    (n={String(rule.params.n ?? 3)})
                  </span>
                )}
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="size-7 text-muted-foreground hover:text-destructive"
                onClick={() => onRemove(idx)}
                title="Remove rule"
              >
                <Trash2 className="size-3.5" />
              </Button>
            </div>
          ))}
        </div>
      )}

      {rules.length === 0 && !showForm && (
        <p className="rounded-md border border-dashed px-4 py-3 text-center text-sm text-muted-foreground">
          No blocking rules configured. The system will use sensible defaults
          based on your column types if none are added.
        </p>
      )}

      {/* Add form */}
      {showForm ? (
        <div className="space-y-3 rounded-md border bg-muted/30 p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="blocking-column">Column</Label>
              <Select
                id="blocking-column"
                value={newColumn}
                onChange={(e) => setNewColumn(e.target.value)}
              >
                {columns.map((col) => (
                  <SelectOption key={col} value={col}>
                    {col}
                  </SelectOption>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="blocking-method">Method</Label>
              <Select
                id="blocking-method"
                value={newMethod}
                onChange={(e) => setNewMethod(e.target.value)}
              >
                {BLOCKING_METHODS.map((m) => (
                  <SelectOption key={m.value} value={m.value}>
                    {m.label}
                  </SelectOption>
                ))}
              </Select>
            </div>
          </div>

          {newMethod === "first_n_chars" && (
            <div className="max-w-[120px] space-y-1.5">
              <Label htmlFor="blocking-n">Characters (n)</Label>
              <Input
                id="blocking-n"
                type="number"
                min={1}
                max={10}
                value={nChars}
                onChange={(e) => setNChars(e.target.value)}
              />
            </div>
          )}

          <p className="text-xs text-muted-foreground">
            {BLOCKING_METHODS.find((m) => m.value === newMethod)?.description}
          </p>

          <div className="flex gap-2">
            <Button size="sm" onClick={handleAdd} disabled={!newColumn}>
              Add Rule
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowForm(false)}
            >
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <Button
          variant="outline"
          size="sm"
          onClick={() => setShowForm(true)}
        >
          <Plus className="mr-1.5 size-3.5" />
          Add Blocking Rule
        </Button>
      )}
    </div>
  );
}
