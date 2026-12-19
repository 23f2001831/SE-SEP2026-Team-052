import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Pipette } from "lucide-react";

/**
 * A colour picker that opens under its button: drag in the square for shade, the bar for hue, set red,
 * green and blue, type a hex code, pick from the screen (where the browser allows), or take a lighter or darker step or a popular colour.
 */

const POPULAR = [
  "#A47864", "#E2725B", "#F5F0E6", "#B5C99A", "#2F5D50", "#1F3A5F", "#C3B1E1", "#FFB5A7",
  "#FFD166", "#06D6A0", "#EF476F", "#118AB2", "#C6FF3D", "#6D4AFF", "#111111", "#FFFFFF",
];

type Hsv = { h: number; s: number; v: number };

function hexToHsv(hex: string): Hsv {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b);
  const d = max - Math.min(r, g, b);
  let h = 0;
  if (d) h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return { h: (h * 60 + 360) % 360, s: max ? d / max : 0, v: max };
}

function hsvToHex({ h, s, v }: Hsv): string {
  const c = v * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const [r, g, b] = h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x];
  return "#" + [r, g, b].map((n) => Math.round((n + v - c) * 255).toString(16).padStart(2, "0")).join("").toUpperCase();
}

/** The colour mixed toward white (amount > 0) or black (amount < 0). */
function mix(hex: string, amount: number): string {
  const to = amount > 0 ? 255 : 0;
  const a = Math.abs(amount);
  return "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - a) + to * a).toString(16).padStart(2, "0")).join("").toUpperCase();
}

const isHex = (v: string) => /^#[0-9A-Fa-f]{6}$/.test(v);

/** The red, green and blue parts of a colour, each 0–255. */
const rgbOf = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const rgbToHex = (rgb: number[]) => "#" + rgb.map((n) => n.toString(16).padStart(2, "0")).join("").toUpperCase();

const HUES = "linear-gradient(to right, #f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00)";
const CHANNELS = ["R", "G", "B"] as const;

interface EyeDropperApi {
  open: () => Promise<{ sRGBHex: string }>;
}

export function ColourPicker({ value, onChange, label, children, className = "", style, extra, startOpen = false }: {
  value: string;
  onChange: (hex: string) => void;
  label: string; // what the button is for, e.g. "colour 2"
  children?: ReactNode; // what the button shows (a swatch by default)
  className?: string;
  style?: CSSProperties;
  extra?: { name: string; colours: string[] }[]; // more rows of swatches, e.g. the brand's colours
  startOpen?: boolean; // open as soon as it appears (a colour just added)
}) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  // Opened after the first render, once the button exists for the panel to sit under.
  useEffect(() => {
    if (startOpen) setOpen(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <>
      <button
        ref={button}
        type="button"
        aria-label={`pick ${label}`}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={className || "h-6 w-10 rounded border-2 border-line"}
        style={style ?? { background: isHex(value) ? value : "#000000" }}
      >
        {children}
      </button>
      {open && <Panel anchor={button.current!} value={isHex(value) ? value.toUpperCase() : "#000000"} onChange={onChange} onClose={() => setOpen(false)} extra={extra} />}
    </>
  );
}

function Panel({ anchor, value, onChange, onClose, extra }: {
  anchor: HTMLElement;
  value: string;
  onChange: (hex: string) => void;
  onClose: () => void;
  extra?: { name: string; colours: string[] }[];
}) {
  const panel = useRef<HTMLDivElement>(null);
  const area = useRef<HTMLDivElement>(null);
  const [hsv, setHsv] = useState(() => hexToHsv(value));
  const [text, setText] = useState(value);
  const [place, setPlace] = useState({ left: -9999, top: 0 });

  // Follow changes from outside (a swatch picked elsewhere), keeping the hue when the colour is grey.
  useEffect(() => {
    if (hsvToHex(hsv) !== value) setHsv(hexToHsv(value));
    setText(value);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  // Sit under the button (or above it when there's no room), inside the window.
  useLayoutEffect(() => {
    const placeIt = () => {
      const a = anchor.getBoundingClientRect();
      const p = panel.current!.getBoundingClientRect();
      const below = a.bottom + 6 + p.height <= innerHeight;
      setPlace({
        left: Math.min(Math.max(8, a.left), innerWidth - p.width - 8),
        top: below ? a.bottom + 6 : Math.max(8, a.top - p.height - 6),
      });
    };
    placeIt();
    addEventListener("resize", placeIt);
    addEventListener("scroll", placeIt, true);
    return () => {
      removeEventListener("resize", placeIt);
      removeEventListener("scroll", placeIt, true);
    };
  }, [anchor]);

  // Close on a click elsewhere or Escape.
  useEffect(() => {
    const down = (e: PointerEvent) => {
      const t = e.target as Node;
      if (!panel.current?.contains(t) && !anchor.contains(t)) onClose();
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation(); // close only the picker, not the window behind it
        onClose();
      }
    };
    document.addEventListener("pointerdown", down);
    document.addEventListener("keydown", key, true);
    return () => {
      document.removeEventListener("pointerdown", down);
      document.removeEventListener("keydown", key, true);
    };
  }, [anchor, onClose]);

  const set = (next: Hsv) => {
    setHsv(next);
    onChange(hsvToHex(next));
  };
  const pickHex = (hex: string) => {
    setHsv(hexToHsv(hex));
    onChange(hex.toUpperCase());
  };
  const fromPointer = (e: React.PointerEvent) => {
    const r = area.current!.getBoundingClientRect();
    const s = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
    const v = 1 - Math.min(1, Math.max(0, (e.clientY - r.top) / r.height));
    set({ ...hsv, s, v });
  };
  const eyeDropper = (window as unknown as { EyeDropper?: new () => EyeDropperApi }).EyeDropper;
  const steps = [0.8, 0.6, 0.4, 0.2, 0, -0.2, -0.4, -0.6].map((a) => mix(value, a));

  return createPortal(
    <div
      ref={panel}
      role="dialog"
      aria-label="Colour picker"
      className="fixed z-[80] w-[248px] space-y-2.5 rounded-2xl border-2 border-fg bg-card p-3 shadow-pop"
      style={place}
    >
      <div
        ref={area}
        role="slider"
        aria-label="Shade: drag for lighter, darker or greyer"
        aria-valuenow={Math.round(hsv.v * 100)}
        tabIndex={0}
        onPointerDown={(e) => {
          (e.target as HTMLElement).setPointerCapture(e.pointerId);
          fromPointer(e);
        }}
        onPointerMove={(e) => e.buttons === 1 && fromPointer(e)}
        onKeyDown={(e) => {
          const step = { ArrowLeft: [-0.02, 0], ArrowRight: [0.02, 0], ArrowUp: [0, 0.02], ArrowDown: [0, -0.02] }[e.key];
          if (!step) return;
          e.preventDefault();
          set({ ...hsv, s: Math.min(1, Math.max(0, hsv.s + step[0])), v: Math.min(1, Math.max(0, hsv.v + step[1])) });
        }}
        className="relative h-36 cursor-crosshair touch-none rounded-xl"
        style={{ background: `linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, transparent), hsl(${hsv.h} 100% 50%)` }}
      >
        <span
          className="pointer-events-none absolute h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white shadow-[0_0_0_1px_rgba(0,0,0,.4)]"
          style={{ left: `${hsv.s * 100}%`, top: `${(1 - hsv.v) * 100}%`, background: value }}
        />
      </div>
      <input
        type="range"
        min={0}
        max={359}
        value={Math.round(hsv.h)}
        aria-label="Hue"
        onChange={(e) => set({ ...hsv, h: Number(e.target.value) })}
        className="colour-slider w-full"
        style={{ background: HUES }}
      />
      <RgbSliders value={value} onPick={pickHex} />
      <div className="flex items-center gap-2">
        <span className="h-8 w-8 shrink-0 rounded-lg border-2 border-fg" style={{ background: value }} />
        <input
          aria-label="Hex code"
          value={text}
          maxLength={7}
          onChange={(e) => {
            const v = e.target.value.trim().replace(/^#?/, "#");
            setText(v);
            if (isHex(v)) pickHex(v);
          }}
          onBlur={() => setText(value)}
          className="field !py-1.5 font-mono text-sm uppercase"
        />
        {eyeDropper && (
          <button
            type="button"
            title="Pick a colour from anywhere on the screen"
            aria-label="pick a colour from the screen"
            onClick={() => new eyeDropper().open().then((r) => pickHex(r.sRGBHex), () => undefined)}
            className="shrink-0 rounded-lg border-2 border-line p-1.5 hover:border-fg"
          >
            <Pipette className="h-4 w-4" />
          </button>
        )}
      </div>
      <SwatchRow name="Lighter · darker" colours={steps} value={value} onPick={pickHex} />
      {extra?.filter((g) => g.colours.length).map((g) => <SwatchRow key={g.name} name={g.name} colours={g.colours} value={value} onPick={pickHex} />)}
      <SwatchRow name="Popular now" colours={POPULAR} value={value} onPick={pickHex} />
    </div>,
    document.body
  );
}

/** Red, green and blue bars, each with a 0–255 box; each bar shows what the colour becomes along it. */
function RgbSliders({ value, onPick }: { value: string; onPick: (hex: string) => void }) {
  const rgb = rgbOf(value);
  const setPart = (i: number, n: number) => onPick(rgbToHex(rgb.map((old, j) => (j === i ? n : old))));
  return (
    <div className="space-y-1.5">
      {CHANNELS.map((name, i) => (
        <ChannelRow
          key={name}
          name={name}
          part={rgb[i]}
          track={`linear-gradient(to right, ${rgbToHex(rgb.map((o, j) => (j === i ? 0 : o)))}, ${rgbToHex(rgb.map((o, j) => (j === i ? 255 : o)))})`}
          onSet={(n) => setPart(i, n)}
        />
      ))}
    </div>
  );
}

function ChannelRow({ name, part, track, onSet }: { name: string; part: number; track: string; onSet: (n: number) => void }) {
  const [text, setText] = useState(String(part));
  useEffect(() => setText(String(part)), [part]);
  const full = { R: "Red", G: "Green", B: "Blue" }[name];
  return (
    <div className="flex items-center gap-2">
      <span className="w-3 text-[11px] font-bold text-muted">{name}</span>
      <input
        type="range"
        min={0}
        max={255}
        value={part}
        aria-label={full}
        onChange={(e) => onSet(Number(e.target.value))}
        className="colour-slider min-w-0 flex-1"
        style={{ background: track }}
      />
      <input
        aria-label={`${full}, 0 to 255`}
        inputMode="numeric"
        value={text}
        maxLength={3}
        onChange={(e) => {
          const v = e.target.value.replace(/\D/g, "");
          setText(v);
          if (v !== "" && Number(v) <= 255) onSet(Number(v));
        }}
        onBlur={() => setText(String(part))}
        className="field !w-12 !px-1.5 !py-0.5 text-center font-mono text-xs"
      />
    </div>
  );
}

function SwatchRow({ name, colours, value, onPick }: { name: string; colours: string[]; value: string; onPick: (c: string) => void }) {
  return (
    <div>
      <p className="mb-1 text-[10px] font-semibold text-muted">{name}</p>
      <div className="grid grid-cols-8 gap-1">
        {colours.map((c, i) => (
          <button
            key={`${c}-${i}`}
            type="button"
            title={c}
            aria-label={`${name}: ${c}`}
            onClick={() => onPick(c)}
            className={`aspect-square rounded-md border ${c.toUpperCase() === value ? "border-fg ring-2 ring-grape/50" : "border-fg/15"}`}
            style={{ background: c }}
          />
        ))}
      </div>
    </div>
  );
}
