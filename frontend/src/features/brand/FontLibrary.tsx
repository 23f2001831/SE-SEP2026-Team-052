import { useEffect, useRef, useState } from "react";
import { Check, Search, Type } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { FONT_LIBRARY, previewFont } from "../studio/editor/fontLibrary";

const ALL = "all";

/**
 * Browse the font library (and the brand's own uploaded fonts) with a live sample in each font, then pick
 * one for headings or body. Each card loads only the letters it shows, and only once it scrolls into view.
 */
export function FontLibrary({ open, onClose, usage, current, ownFonts, onPick }: {
  open: boolean;
  onClose: () => void;
  usage: "headings" | "body";
  current: string;
  ownFonts: string[]; // the brand's uploaded font families, already loaded
  onPick: (name: string) => void;
}) {
  const [style, setStyle] = useState(ALL);
  const [query, setQuery] = useState("");
  const [sample, setSample] = useState(usage === "headings" ? "New season, new colours" : "Every piece made in small batches.");
  const [shown, setShown] = useState(sample); // the sample once typing pauses, so previews don't load on every key
  useEffect(() => {
    const t = setTimeout(() => setShown(sample), 400);
    return () => clearTimeout(t);
  }, [sample]);

  const groups = [
    ...(ownFonts.length ? [{ id: "own", label: "Brand files", hint: "Uploaded for this brand", fonts: ownFonts }] : []),
    ...FONT_LIBRARY,
  ]
    .filter((g) => style === ALL || g.id === style)
    .map((g) => ({ ...g, fonts: g.fonts.filter((f) => f.toLowerCase().includes(query.trim().toLowerCase())) }))
    .filter((g) => g.fonts.length);

  return (
    <Dialog open={open} onClose={onClose} title={`Choose a ${usage === "headings" ? "heading" : "body"} font`} icon={<Type className="h-5 w-5 text-grape" />} size="xl">
      <div className="space-y-3">
        <div className="grid gap-2 sm:grid-cols-[1fr_1.4fr]">
          <label className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input aria-label="search fonts" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="search fonts" className="field !pl-9" />
          </label>
          <input aria-label="sample text" value={sample} maxLength={60} onChange={(e) => setSample(e.target.value)} placeholder="type your own sample" className="field" />
        </div>
        <div role="tablist" aria-label="font styles" className="flex flex-wrap gap-1.5">
          {[{ id: ALL, label: "All" }, ...(ownFonts.length ? [{ id: "own", label: "Brand files" }] : []), ...FONT_LIBRARY].map((s) => (
            <button
              key={s.id}
              role="tab"
              aria-selected={style === s.id}
              onClick={() => setStyle(s.id)}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${style === s.id ? "bg-ink text-white" : "border border-line hover:border-fg"}`}
            >
              {s.label}
            </button>
          ))}
        </div>

        <div className="no-scrollbar max-h-[55vh] space-y-5 overflow-y-auto pr-1">
          {groups.map((g) => (
            <section key={g.id} aria-label={g.label}>
              <p className="mb-2 text-xs">
                <b>{g.label}</b> <span className="text-muted">· {g.hint}</span>
              </p>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {g.fonts.map((f) => (
                  <FontCard key={f} name={f} sample={shown || f} own={g.id === "own"} on={f === current} onPick={() => onPick(f)} />
                ))}
              </div>
            </section>
          ))}
          {!groups.length && <p className="py-8 text-center text-sm text-muted">No font by that name. You can still type any Google Font's name in the box.</p>}
        </div>
      </div>
    </Dialog>
  );
}

function FontCard({ name, sample, own, on, onPick }: { name: string; sample: string; own: boolean; on: boolean; onPick: () => void }) {
  const card = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (own) return; // the brand's own files are loaded already
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) {
        previewFont(name, sample + name);
        io.disconnect();
      }
    });
    io.observe(card.current!);
    return () => io.disconnect();
  }, [name, sample, own]);

  return (
    <button
      ref={card}
      type="button"
      onClick={onPick}
      aria-pressed={on}
      aria-label={`use ${name}`}
      className={`group relative rounded-2xl border-2 p-3 text-left transition hover:-translate-y-0.5 hover:shadow-pop-sm ${on ? "border-grape bg-grape/5" : "border-line bg-card hover:border-fg"}`}
    >
      <span className="block truncate text-[22px] leading-tight" style={{ fontFamily: `"${name}", system-ui` }}>
        {sample}
      </span>
      <span className="mt-1.5 flex items-center justify-between text-[11px] text-muted">
        <span style={{ fontFamily: `"${name}", system-ui` }}>{name}</span>
        {on ? <Check className="h-3.5 w-3.5 text-grape" /> : <span className="opacity-0 group-hover:opacity-100">use it</span>}
      </span>
    </button>
  );
}
