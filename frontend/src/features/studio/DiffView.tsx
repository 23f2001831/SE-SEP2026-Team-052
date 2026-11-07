import { wordDiff } from "../../lib/diff";

/** Shows what changed between two versions: additions highlighted, removals struck through. */
export function DiffView({ before, after }: { before: string; after: string }) {
  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed">
      {wordDiff(before, after).map((p, i) =>
        p.kind === "same" ? (
          <span key={i}>{p.text}</span>
        ) : p.kind === "add" ? (
          <ins key={i} className="rounded bg-lime-50 px-0.5 text-lime-800 no-underline dark:text-lime">
            {p.text}
          </ins>
        ) : (
          <del key={i} className="rounded bg-bubble-50 px-0.5 text-bubble">
            {p.text}
          </del>
        )
      )}
    </p>
  );
}
