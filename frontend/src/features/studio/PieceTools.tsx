import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, Download, Pencil, Sparkles, Wand2, X } from "lucide-react";
import { downloadVisual, editContentBody, errMsg, tweakContent, type Flag, type PieceDetail } from "../../lib/api";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { Textarea } from "../../components/ui/textarea";

const QUICK = [
  { label: "Shorter", text: "Make it noticeably shorter, keep the hook." },
  { label: "Punchier", text: "Make it punchier and more energetic." },
  { label: "More formal", text: "Make the tone more professional and formal." },
  { label: "Add emoji", text: "Add a few fitting emoji without overdoing it." },
  { label: "Add a stat", text: "Add one concrete number or data point (only if it is in the core message facts)." },
];

/** Brand-check flags, quick remixes, manual edit and PNG export for one piece. */
export function PieceTools({ detail, queryKey, editable }: { detail: PieceDetail; queryKey: unknown[]; editable: boolean }) {
  const qc = useQueryClient();
  const current = detail.versions[detail.versions.length - 1];
  const rawFlags = (current?.grounding as { flags?: Flag[] } | null)?.flags;
  const checked = Array.isArray(rawFlags);
  const flags = (rawFlags || []) as Flag[];
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [busyLabel, setBusyLabel] = useState("");

  const done = (d: PieceDetail) => {
    setError("");
    qc.setQueryData(queryKey, d);
    qc.invalidateQueries({ queryKey: ["pieces", detail.campaign_id] });
    qc.invalidateQueries({ queryKey: ["review-list"] });
  };
  const tweak = useMutation({
    mutationFn: (instruction: string) => tweakContent(detail.id, instruction),
    onSuccess: done,
    onError: (e: unknown) => setError(errMsg(e)),
    onSettled: () => setBusyLabel(""),
  });
  const save = useMutation({
    mutationFn: () => editContentBody(detail.id, draft),
    onSuccess: (d) => {
      done(d);
      setEditing(false);
    },
    onError: (e: unknown) => setError(errMsg(e)),
  });
  const dl = useMutation({ mutationFn: () => downloadVisual(detail.id), onError: (e: unknown) => setError(errMsg(e)) });

  return (
    <div className="mb-3 space-y-2">
      {flags.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {flags.map((f, i) => (
            <motion.span
              key={`${f.code}-${i}`}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className={`flex items-center gap-1.5 rounded-full border-2 py-1 pl-2.5 pr-1 text-xs font-semibold ${
                f.severity === "error" ? "border-bubble/40 bg-bubble-50 text-bubble" : "border-tang/40 bg-tang-50 text-tang"
              }`}
            >
              <AlertTriangle className="h-3.5 w-3.5" /> {f.message}
              {editable && (
                <button
                  disabled={tweak.isPending}
                  onClick={() => { setBusyLabel(f.code); tweak.mutate(f.fix); }}
                  className="ml-1 rounded-full bg-card px-2 py-0.5 text-[11px] font-bold text-fg hover:bg-grape hover:text-white disabled:opacity-50"
                >
                  {busyLabel === f.code ? "Fixing…" : "Fix"}
                </button>
              )}
            </motion.span>
          ))}
        </div>
      )}
      {checked && flags.length === 0 && (
        <p className="flex items-center gap-1 text-xs font-semibold text-muted"><Check className="h-3.5 w-3.5 text-lime-800 dark:text-lime" /> Passes brand &amp; channel checks</p>
      )}

      <div className="flex flex-wrap items-center gap-1.5">
        {editable && (
          <>
            <Wand2 className="h-4 w-4 text-grape" />
            {QUICK.map((q) => (
              <motion.button
                key={q.label}
                whileTap={{ scale: 0.94 }}
                disabled={tweak.isPending}
                onClick={() => { setBusyLabel(q.label); tweak.mutate(q.text); }}
                className="rounded-full border-2 border-line bg-card px-2.5 py-1 text-xs font-semibold hover:border-grape hover:text-grape disabled:opacity-50"
              >
                {busyLabel === q.label ? <Sparkles className="inline h-3 w-3 animate-spin" /> : null} {q.label}
              </motion.button>
            ))}
            <button
              onClick={() => { setDraft(current?.body || ""); setEditing((e) => !e); }}
              className="flex items-center gap-1 rounded-full border-2 border-line bg-card px-2.5 py-1 text-xs font-semibold hover:border-grape hover:text-grape"
            >
              <Pencil className="h-3 w-3" /> Edit
            </button>
          </>
        )}
        <button
          onClick={() => dl.mutate()}
          disabled={dl.isPending}
          className="ml-auto flex items-center gap-1 rounded-full border-2 border-line bg-card px-2.5 py-1 text-xs font-semibold hover:border-grape hover:text-grape disabled:opacity-50"
          title="Download the post image as PNG"
        >
          <Download className="h-3 w-3" /> {dl.isPending ? "Rendering…" : "PNG"}
        </button>
      </div>

      <AnimatePresence>
        {editing && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <Textarea rows={6} value={draft} onChange={(e) => setDraft(e.target.value)} className="text-sm" />
            <div className="mt-2 flex gap-2">
              <Button size="sm" loading={save.isPending} disabled={!draft.trim()} onClick={() => save.mutate()}><Check className="h-3.5 w-3.5" /> Save</Button>
              <Button size="sm" variant="ghost" onClick={() => setEditing(false)}><X className="h-3.5 w-3.5" /> Cancel</Button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <ErrorNote message={error} />
    </div>
  );
}
