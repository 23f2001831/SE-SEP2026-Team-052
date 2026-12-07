import type { ReactNode } from "react";

/**
 * Shows a copilot message the way it was written: paragraphs, bullet and numbered lists, and **bold**.
 * Models answer in Markdown; this covers the few parts they use in short replies, without
 * a Markdown library and without inserting raw HTML.
 */
export function ChatText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const closeList = () => {
    if (!list) return;
    const items = list.items.map((item, i) => <li key={i}>{bold(item)}</li>);
    blocks.push(
      list.ordered ? (
        <ol key={blocks.length} className="list-decimal space-y-0.5 pl-5">{items}</ol>
      ) : (
        <ul key={blocks.length} className="list-disc space-y-0.5 pl-5">{items}</ul>
      ),
    );
    list = null;
  };

  for (const raw of text.split("\n")) {
    const line = raw.trim();
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);
    if (bullet || numbered) {
      const ordered = !!numbered;
      if (list && list.ordered !== ordered) closeList();
      if (!list) list = { ordered, items: [] };
      list.items.push((bullet ?? numbered)![1]);
      continue;
    }
    closeList();
    if (line) blocks.push(<p key={blocks.length}>{bold(line)}</p>);
  }
  closeList();

  return <div className="space-y-1.5 break-words">{blocks}</div>;
}

/** Turns **text** into bold; everything else stays plain text. */
function bold(line: string): ReactNode[] {
  return line.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? <strong key={i}>{part.slice(2, -2)}</strong> : part,
  );
}
