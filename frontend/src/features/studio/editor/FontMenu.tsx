import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Search, Upload } from "lucide-react";
import { FONT_LIBRARY, previewFont } from "./fontLibrary";

/**
 * The text tool's font menu. Unlike a plain dropdown, every name is drawn in its own font, so the fonts can be
 * told apart at a glance. Library names load just their own letters, and only once they scroll into view.
 */
export function FontMenu({ value, brandFonts, headingFont, bodyFont, myFonts, onPick, onUpload }: {
  value: string;
  brandFonts: string[]; // loaded in full already
  headingFont?: string;
  bodyFont?: string;
  myFonts: string[]; // uploaded in this editor, loaded already
  onPick: (name: string) => void;
  onUpload: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);

  // Close on a click elsewhere or Escape (only the menu, not the editor behind it).
  useEffect(() => {
    if (!open) return;
    const down = (e: PointerEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setOpen(false);
    };
    document.addEventListener("pointerdown", down);
    document.addEventListener("keydown", key, true);
    // Start with the current font in view.
    list.current?.querySelector("[aria-selected=true]")?.scrollIntoView({ block: "center" });
    return () => {
      document.removeEventListener("pointerdown", down);
      document.removeEventListener("keydown", key, true);
    };
  }, [open]);

  const q = query.trim().toLowerCase();
  const taken = new Set([...brandFonts, ...myFonts]);
  const groups = [
    { id: "brand", label: "Brand fonts", fonts: brandFonts, loaded: true },
    { id: "mine", label: "Your fonts", fonts: myFonts, loaded: true },
    ...FONT_LIBRARY.map((s) => ({ id: s.id, label: s.label, fonts: s.fonts.filter((f) => !taken.has(f)), loaded: false })),
  ]
    .map((g) => ({ ...g, fonts: g.fonts.filter((f) => f.toLowerCase().includes(q)) }))
    .filter((g) => g.fonts.length);

  const pick = (name: string) => {
    onPick(name);
    setOpen(false);
    setQuery("");
  };
  const role = (f: string) => (f === headingFont ? "headlines" : f === bodyFont ? "text" : "");

  return (
    <div ref={box}>
      <button
        type="button"
        aria-label="Font"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={`flex w-full items-center justify-between rounded-xl border-2 bg-card px-3 py-1.5 text-left text-sm ${open ? "border-fg" : "border-line hover:border-fg"}`}
      >
        <span className="truncate" style={{ fontFamily: `"${value}", sans-serif` }}>{value}</span>
        <ChevronDown className={`h-4 w-4 shrink-0 transition ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div className="mt-1.5 overflow-hidden rounded-xl border-2 border-fg bg-card shadow-pop-sm">
          <label className="relative block border-b border-line">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <input
              autoFocus
              aria-label="search fonts"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && groups[0] && pick(groups[0].fonts[0])}
              placeholder="search fonts"
              className="w-full bg-transparent py-2 pl-8 pr-2 text-sm outline-none"
            />
          </label>
          <div ref={list} role="listbox" aria-label="Fonts" className="max-h-72 overflow-y-auto py-1">
            {groups.map((g) => (
              <div key={g.id} role="group" aria-label={g.label}>
                <p className="px-3 pb-0.5 pt-2 text-[10px] font-bold uppercase tracking-wide text-muted">{g.label}</p>
                {g.fonts.map((f) => (
                  <FontOption key={f} name={f} on={f === value} loaded={g.loaded} root={list} tag={g.id === "brand" ? role(f) : ""} onPick={() => pick(f)} />
                ))}
              </div>
            ))}
            {!groups.length && <p className="px-3 py-4 text-center text-xs text-muted">No font by that name.</p>}
          </div>
          <button
            type="button"
            onClick={() => {
              setOpen(false);
              onUpload();
            }}
            className="flex w-full items-center gap-2 border-t border-line px-3 py-2 text-xs font-semibold text-muted hover:bg-haze hover:text-fg"
          >
            <Upload className="h-3.5 w-3.5" /> Upload a font file…
          </button>
        </div>
      )}
    </div>
  );
}

function FontOption({ name, on, loaded, root, tag, onPick }: {
  name: string;
  on: boolean;
  loaded: boolean;
  root: React.RefObject<HTMLDivElement>;
  tag: string;
  onPick: () => void;
}) {
  const row = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (loaded) return;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) {
        previewFont(name, name);
        io.disconnect();
      }
    }, { root: root.current });
    io.observe(row.current!);
    return () => io.disconnect();
  }, [name, loaded, root]);

  return (
    <button
      ref={row}
      type="button"
      role="option"
      aria-selected={on}
      onClick={onPick}
      className={`flex w-full items-center gap-2 px-3 py-1.5 text-left text-[15px] ${on ? "bg-grape/10" : "hover:bg-haze"}`}
    >
      <span className="min-w-0 flex-1 truncate" style={{ fontFamily: `"${name}", system-ui` }}>{name}</span>
      {tag && <span className="shrink-0 rounded-full bg-haze px-1.5 text-[10px] font-semibold text-muted">{tag}</span>}
      {on && <Check className="h-3.5 w-3.5 shrink-0 text-grape" />}
    </button>
  );
}
