import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, ImageIcon, Layers3, Type } from "lucide-react";
import { errMsg, selectOption, type PieceDetail, type Visual } from "../../lib/api";
import { GRADIENTS } from "../../lib/gradients";
import { ErrorNote } from "../../components/ui/error";

export const SELECTABLE = ["draft", "changes_requested", "rejected"];

export function readGrounding(detail?: PieceDetail) {
  const v = detail?.versions[detail.versions.length - 1];
  const g = (v?.grounding || {}) as { options?: string[]; selected?: number; visual?: Visual };
  return { options: g.options || [], selected: g.selected ?? 0, visual: g.visual };
}

/** Choose between generated copy options and style the gradient visual. */
export function OptionPicker({ detail, queryKey }: { detail: PieceDetail; queryKey: unknown[] }) {
  const qc = useQueryClient();
  const { options, selected, visual } = readGrounding(detail);
  const [text, setText] = useState(visual?.text || "");
  const [error, setError] = useState("");
  useEffect(() => setText(visual?.text || ""), [visual?.text]);

  const m = useMutation({
    mutationFn: (payload: { index?: number; visual?: Partial<Visual> }) => selectOption(detail.id, payload),
    onSuccess: (d) => {
      setError("");
      qc.setQueryData(queryKey, d);
      qc.invalidateQueries({ queryKey: ["review-bodies"] });
    },
    onError: (e: unknown) => setError(errMsg(e)),
  });

  const saveText = () => text !== (visual?.text || "") && m.mutate({ visual: { text } });

  return (
    <div className="mb-3 space-y-3 rounded-3xl border-2 border-line bg-card p-4">
      {options.length > 1 && (
        <div>
          <p className="eyebrow mb-2 flex items-center gap-1"><Layers3 className="h-3.5 w-3.5" /> Pick your vibe · {options.length} options</p>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            {options.map((o, i) => {
              const on = i === selected;
              return (
                <motion.button
                  key={i}
                  whileHover={{ y: -3 }}
                  whileTap={{ scale: 0.97 }}
                  disabled={m.isPending}
                  onClick={() => !on && m.mutate({ index: i })}
                  aria-pressed={on}
                  className={`relative rounded-2xl border-2 p-3 text-left text-xs transition-colors ${on ? "border-fg bg-grape-50 shadow-pop-sm" : "border-line bg-haze hover:border-grape/40"}`}
                >
                  <span className="mb-1 flex items-center justify-between font-bold">
                    Option {i + 1}
                    {on && (
                      <motion.span layoutId={`opt-${detail.id}`} className="flex h-5 w-5 items-center justify-center rounded-full bg-lime text-ink">
                        <Check className="h-3 w-3" strokeWidth={3} />
                      </motion.span>
                    )}
                  </span>
                  <span className="line-clamp-4 text-muted">{o.replace(/^#+\s*/gm, "")}</span>
                </motion.button>
              );
            })}
          </div>
        </div>
      )}

      <div>
        <p className="eyebrow mb-2 flex items-center gap-1"><ImageIcon className="h-3.5 w-3.5" /> Visual</p>
        <div className="flex flex-wrap items-center gap-2">
          {GRADIENTS.map((g, i) => {
            const on = (visual?.gradient ?? 0) === i;
            return (
              <motion.button
                key={g.name}
                whileHover={{ scale: 1.15 }}
                whileTap={{ scale: 0.9 }}
                onClick={() => !on && m.mutate({ visual: { gradient: i } })}
                title={g.name}
                aria-label={`Gradient ${g.name}`}
                aria-pressed={on}
                style={{ background: g.css }}
                className={`h-8 w-8 rounded-full border-2 ${on ? "border-fg ring-4 ring-grape/30" : "border-card"}`}
              />
            );
          })}
        </div>
        <div className="relative mt-2">
          <Type className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            value={text}
            maxLength={200}
            onChange={(e) => setText(e.target.value)}
            onBlur={saveText}
            onKeyDown={(e) => e.key === "Enter" && (e.currentTarget as HTMLInputElement).blur()}
            placeholder="Text on the image"
            className="field !py-2 pl-10"
          />
        </div>
      </div>
      <ErrorNote message={error} />
    </div>
  );
}
