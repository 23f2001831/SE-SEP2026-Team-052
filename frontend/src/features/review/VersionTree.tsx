import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { CornerDownRight, GitPullRequestArrow, MessageSquare } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { handle } from "../../lib/handle";
import { spring } from "../../lib/motion";
import { ago } from "../../lib/time";
import { DiffView } from "../studio/DiffView";
import type { ReviewPost } from "./api";

/**
 * The post's story as a tree: each version is a node on one line, newest first. What happened to a version
 * hangs off it as leaves: the decision made on it, edits suggested on it (and the version that applied them),
 * and comments. Click a version to read its text or see what changed from the one before.
 */
export function VersionTree({ post }: { post: ReviewPost }) {
  const versions = [...(post.versions ?? [])].reverse(); // newest first
  const [picked, setPicked] = useState<number | undefined>(post.current_version);
  const pick = (n: number) => {
    setPicked((p) => (p === n ? undefined : n));
    requestAnimationFrame(() => document.getElementById(`version-${post.id}-${n}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  };

  if (!versions.length) return null;
  return (
    <ol className="relative" aria-label="Version history">
      {/* the trunk */}
      <span aria-hidden className="absolute bottom-3 left-[9px] top-3 w-0.5 rounded-full bg-line" />
      {versions.map((v, i) => {
        const prev = versions[i + 1];
        const current = v.number === post.current_version;
        const open = picked === v.number;
        const decisions = post.history.filter((h) => h.version === v.number);
        const comments = (post.comments ?? []).filter((c) => c.version === v.number);
        const decided = decisions[decisions.length - 1];
        return (
          <li key={v.number} id={`version-${post.id}-${v.number}`} className="relative pb-3 pl-7 last:pb-0">
            {/* the node: filled for the live version, coloured by the decision made on it */}
            <span
              aria-hidden
              className={`absolute left-0 top-1.5 h-5 w-5 rounded-full border-2 ${
                current ? "border-fg bg-lime" : decided ? nodeColour(decided.status) : "border-line bg-card"
              }`}
            />
            <button
              type="button"
              onClick={() => pick(v.number)}
              aria-expanded={open}
              className={`w-full rounded-xl px-2 py-1.5 text-left transition hover:bg-haze ${open ? "bg-haze" : ""}`}
            >
              <span className="flex items-center gap-2">
                <span className="font-display text-sm font-bold">v{v.number}</span>
                {current && <span className="rounded-full bg-fg px-1.5 text-[10px] font-bold text-card">live</span>}
                <span className="min-w-0 flex-1 truncate text-xs text-muted">{noteOf(v.note)}</span>
                <span className="shrink-0 text-[11px] text-muted">{ago(v.created_at)}</span>
              </span>
              <span className="mt-0.5 block text-[11px] text-muted">by {handle(v.created_by)}</span>
            </button>

            {/* the text of this version, opened by clicking it */}
            <AnimatePresence initial={false}>
              {open && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={spring} className="overflow-hidden">
                  <VersionText body={v.body} before={prev?.body} prevNumber={prev?.number} />
                </motion.div>
              )}
            </AnimatePresence>

            {/* leaves: what happened to this version */}
            {(decisions.length > 0 || comments.length > 0) && (
              <ul className="mt-1 space-y-1">
                {decisions.map((h, j) => (
                  <Leaf key={`d${j}`}>
                    <span className="flex flex-wrap items-center gap-1.5">
                      <Badge tone={h.status} />
                      <span className="text-muted">{handle(h.by)} · {ago(h.at)}</span>
                    </span>
                    <span className="mt-0.5 block">“{h.reason}”</span>
                  </Leaf>
                ))}
                {comments.map((c) =>
                  c.suggestion ? (
                    <Leaf key={c.id} dashed>
                      <span className="flex items-center gap-1.5 font-semibold text-grape-700 dark:text-grape-100">
                        <GitPullRequestArrow className="h-3 w-3" /> {handle(c.author)} suggested an edit
                      </span>
                      {c.body && <span className="mt-0.5 block text-muted">“{c.body}”</span>}
                      <span className="mt-0.5 line-clamp-2 block">{c.suggestion}</span>
                      {c.applied_in ? (
                        <button type="button" onClick={() => pick(c.applied_in!)} className="mt-0.5 flex items-center gap-1 font-semibold text-lime-800 hover:underline dark:text-lime">
                          <CornerDownRight className="h-3 w-3" /> applied in v{c.applied_in}
                        </button>
                      ) : (
                        <span className="mt-0.5 block text-muted">not applied</span>
                      )}
                    </Leaf>
                  ) : (
                    <Leaf key={c.id}>
                      <span className="flex items-center gap-1.5 text-muted">
                        <MessageSquare className="h-3 w-3" /> {handle(c.author)} · {ago(c.at)}
                      </span>
                      <span className="mt-0.5 block">{c.body}</span>
                    </Leaf>
                  )
                )}
              </ul>
            )}
          </li>
        );
      })}
    </ol>
  );
}

/** A leaf on a version node, joined to it by a short branch. */
function Leaf({ children, dashed = false }: { children: React.ReactNode; dashed?: boolean }) {
  return (
    <li className="relative ml-2 pl-3">
      <span aria-hidden className="absolute -left-[22px] top-3 h-0.5 w-[30px] rounded-full bg-line" />
      <div className={`rounded-xl border bg-card px-2.5 py-1.5 text-xs ${dashed ? "border-dashed border-grape/40" : "border-line"}`}>{children}</div>
    </li>
  );
}

/** A version's text, or what changed from the version before it. */
function VersionText({ body, before, prevNumber }: { body: string; before?: string; prevNumber?: number }) {
  const [diff, setDiff] = useState(before !== undefined);
  return (
    <div className="mb-1 ml-2 mt-1 rounded-xl border border-line bg-card p-2.5">
      {before !== undefined && (
        <div className="mb-1.5 flex gap-1 text-[11px] font-semibold">
          {[
            [true, `changes from v${prevNumber}`],
            [false, "full text"],
          ].map(([value, label]) => (
            <button
              key={String(value)}
              type="button"
              onClick={() => setDiff(value as boolean)}
              className={`rounded-full px-2 py-0.5 ${diff === value ? "bg-fg text-card" : "text-muted hover:text-fg"}`}
            >
              {label as string}
            </button>
          ))}
        </div>
      )}
      <div className="max-h-64 overflow-y-auto text-[13px]">
        {diff && before !== undefined ? <DiffView before={before} after={body} /> : <p className="whitespace-pre-wrap text-sm leading-relaxed">{body}</p>}
      </div>
    </div>
  );
}

/** How the version was made, with e-mails shortened to @handles. */
function noteOf(note: string): string {
  return (note || "edited").replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, (email) => handle(email));
}

function nodeColour(status: string): string {
  switch (status) {
    case "changes_requested":
      return "border-tang bg-tang-50";
    case "approved":
    case "awaiting_signoff":
      return "border-lime-800 bg-lime-50";
    case "rejected":
      return "border-bubble bg-bubble-50";
    default:
      return "border-sky bg-sky-50";
  }
}
