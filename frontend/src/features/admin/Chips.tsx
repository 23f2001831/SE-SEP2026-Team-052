import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { X } from "lucide-react";
import { spring } from "../../lib/motion";

/** Removable chip list with an inline "add" input. */
export function Chips({
  label,
  values,
  onChange,
  readOnly,
  placeholder,
  tone = "grape",
}: {
  label: string;
  values: string[];
  onChange: (v: string[]) => void;
  readOnly?: boolean;
  placeholder?: string;
  tone?: "grape" | "bubble";
}) {
  const [draft, setDraft] = useState("");
  const cls = tone === "bubble" ? "bg-bubble-50 text-bubble-700 border-bubble/40" : "bg-grape-50 text-grape-700 border-grape/30 dark:text-grape-100";
  const add = () => {
    const v = draft.trim();
    if (v && !values.includes(v)) onChange([...values, v]);
    setDraft("");
  };
  return (
    <div>
      <p className="mb-1.5 text-sm font-semibold">{label}</p>
      <motion.ul layout className="flex flex-wrap gap-1.5">
        <AnimatePresence initial={false}>
          {values.map((v) => (
            <motion.li
              key={v}
              layout
              initial={{ opacity: 0, scale: 0.6 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.6 }}
              transition={spring}
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-bold ${cls}`}
            >
              {v}
              {!readOnly && (
                <button type="button" aria-label={`remove ${v}`} onClick={() => onChange(values.filter((x) => x !== v))} className="rounded-full hover:opacity-70">
                  <X className="h-3 w-3" />
                </button>
              )}
            </motion.li>
          ))}
        </AnimatePresence>
      </motion.ul>
      {!readOnly && (
        <input
          aria-label={`add to ${label}`}
          className="field mt-2"
          value={draft}
          placeholder={placeholder}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add();
            }
          }}
          onBlur={add}
        />
      )}
    </div>
  );
}
