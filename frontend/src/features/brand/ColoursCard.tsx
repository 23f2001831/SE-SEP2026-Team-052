import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Palette, Pencil, Plus, X } from "lucide-react";
import { ColourPicker } from "../../components/ColourPicker";
import { cleanHex, textOn } from "./colour";
import { Section } from "./Section";

const MAX = 8; // the API keeps at most 8 colours

/**
 * The brand colours, in order (the first is the main one). Each swatch says whether white or black text
 * reads on it. Colours taken from a logo wait above the list until they're used.
 */
export function ColoursCard({ palette, readOnly, onChange, suggested, onClearSuggested }: {
  palette: string[];
  readOnly: boolean;
  onChange: (p: string[]) => void;
  suggested: string[];
  onClearSuggested: () => void;
}) {
  const set = (i: number, c: string) => onChange(palette.map((x, j) => (j === i ? c : x)));
  const move = (i: number, by: number) => {
    const next = [...palette];
    [next[i], next[i + by]] = [next[i + by], next[i]];
    onChange(next);
  };
  const fresh = suggested.filter((c) => !palette.includes(c));
  const [added, setAdded] = useState<number | null>(null); // a colour just added opens its picker
  const add = () => {
    setAdded(palette.length);
    onChange([...palette, fresh[0] ?? "#888888"]);
  };

  return (
    <Section icon={Palette} title="Colours" hint={readOnly ? "The first colour is the main one. The image editor and the image templates use them in this order." : "Click a colour to change it. The first is the main one; the image editor and the image templates use them in this order."}>
      {!readOnly && fresh.length > 0 && (
        <div className="mb-3 rounded-2xl border border-grape/30 bg-grape/5 p-3">
          <p className="mb-2 text-xs font-semibold">From the logo: click one to add it</p>
          <div className="flex flex-wrap items-center gap-2">
            {fresh.map((c) => (
              <button
                key={c}
                type="button"
                disabled={palette.length >= MAX}
                onClick={() => onChange([...palette, c])}
                aria-label={`add ${c}`}
                title={c}
                className="h-8 w-8 rounded-xl border-2 border-fg shadow-pop-sm transition hover:-translate-y-0.5 disabled:opacity-40"
                style={{ background: c }}
              />
            ))}
            <button type="button" onClick={() => onChange(suggested.slice(0, MAX))} className="ml-1 rounded-full bg-ink px-3 py-1 text-xs font-semibold text-white">
              use these instead
            </button>
            <button type="button" onClick={onClearSuggested} className="text-xs font-semibold text-muted hover:text-fg">
              dismiss
            </button>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        {palette.map((c, i) => (
          <Swatch
            key={i}
            colour={c}
            index={i}
            palette={palette}
            startOpen={i === added}
            readOnly={readOnly}
            onChange={(v) => set(i, v)}
            onRemove={() => onChange(palette.filter((_, j) => j !== i))}
            onLeft={i > 0 ? () => move(i, -1) : undefined}
            onRight={i < palette.length - 1 ? () => move(i, 1) : undefined}
          />
        ))}
        {!readOnly && palette.length < MAX && (
          <button
            type="button"
            onClick={add}
            aria-label="add a colour"
            className="flex h-[72px] w-[72px] items-center justify-center rounded-2xl border-2 border-dashed border-line text-muted hover:border-grape hover:text-grape"
          >
            <Plus className="h-5 w-5" />
          </button>
        )}
      </div>
      {palette.length === 0 && <p className="mt-2 text-sm text-muted">No colours yet{readOnly ? "." : ": add one, or take them from a logo."}</p>}
    </Section>
  );
}

function Swatch({ colour, index, palette, startOpen, readOnly, onChange, onRemove, onLeft, onRight }: {
  colour: string;
  index: number;
  palette: string[];
  startOpen: boolean;
  readOnly: boolean;
  onChange: (c: string) => void;
  onRemove: () => void;
  onLeft?: () => void;
  onRight?: () => void;
}) {
  const [text, setText] = useState(colour);
  useEffect(() => setText(colour), [colour]);
  const { ink, ratio } = textOn(colour);
  const passes = ratio >= 4.5;
  return (
    <div className="group flex w-[88px] flex-col items-center gap-1">
      <div className="group/sw relative h-[72px] w-[72px] overflow-hidden rounded-2xl border-2 border-fg shadow-pop-sm" style={{ background: colour }}>
        <span className="absolute inset-0 flex items-center justify-center font-display text-lg font-bold group-hover/sw:opacity-0" style={{ color: ink }}>
          Aa
        </span>
        {!readOnly && (
          <>
            <span className="absolute inset-0 hidden items-center justify-center text-xs font-bold group-hover/sw:flex" style={{ color: ink }}>
              change
            </span>
            <Pencil className="absolute bottom-1 right-1 h-3 w-3 opacity-70" style={{ color: ink }} />
          </>
        )}
        {!readOnly && (
          <ColourPicker
            value={colour}
            onChange={onChange}
            label={`colour ${index + 1}`}
            className="absolute inset-0 cursor-pointer"
            style={{ background: "transparent" }}
            extra={[{ name: "Brand", colours: palette }]}
            startOpen={startOpen}
          />
        )}
        {!readOnly && (
          <button type="button" onClick={onRemove} aria-label={`remove ${colour}`} className="absolute right-0.5 top-0.5 hidden rounded-full bg-ink/70 p-0.5 text-white group-hover:block focus:block">
            <X className="h-3 w-3" />
          </button>
        )}
        {index === 0 && <span className="absolute bottom-0.5 left-1 text-[9px] font-bold uppercase" style={{ color: ink }}>main</span>}
      </div>
      {readOnly ? (
        <span className="font-mono text-[11px] text-muted">{colour}</span>
      ) : (
        <input
          aria-label={`colour ${index + 1} hex`}
          value={text}
          maxLength={7}
          onChange={(e) => setText(e.target.value)}
          onBlur={() => {
            const hex = cleanHex(text);
            if (hex) onChange(hex);
            else setText(colour);
          }}
          onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
          className="w-[76px] rounded-lg border border-line bg-transparent px-1 text-center font-mono text-[11px] focus:border-grape focus:outline-none"
        />
      )}
      <span
        className={`text-[10px] font-semibold ${passes ? "text-emerald-700 dark:text-emerald-300" : "text-tang-700"}`}
        title={`${ink === "#FFFFFF" ? "White" : "Black"} text on this colour has a contrast of ${ratio.toFixed(1)} : 1. 4.5 or more is easy to read.`}
      >
        {ink === "#FFFFFF" ? "white" : "black"} text {ratio.toFixed(1)} {passes ? "✓" : "· large only"}
      </span>
      {!readOnly && (onLeft || onRight) && (
        <div className="flex">
          <button type="button" disabled={!onLeft} onClick={onLeft} aria-label={`move ${colour} left`} className="rounded p-0.5 text-muted hover:text-fg disabled:opacity-20">
            <ChevronLeft className="h-3.5 w-3.5" />
          </button>
          <button type="button" disabled={!onRight} onClick={onRight} aria-label={`move ${colour} right`} className="rounded p-0.5 text-muted hover:text-fg disabled:opacity-20">
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}
