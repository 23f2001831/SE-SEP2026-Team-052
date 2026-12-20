/**
 * The image editor's document and how it is drawn. Everything is plain data (so undo is just keeping old copies)
 * and one `draw` function paints it onto a canvas: the picture, its colour adjustments and colour mask, then
 * the layers (text, logos and pictures, shapes) in order.
 */

import { imageBlob } from "../api";

export interface Adjust {
  brightness: number; // 100 = unchanged
  contrast: number; // 100 = unchanged
  saturation: number; // 100 = unchanged, 0 = black and white
  warmth: number; // -50 (cooler) to 50 (warmer)
  blur: number; // pixels at the final size
}
export const NO_ADJUST: Adjust = { brightness: 100, contrast: 100, saturation: 100, warmth: 0, blur: 0 };

/** One-click looks, made of the same five sliders. */
export const LOOKS: { name: string; adjust: Adjust }[] = [
  { name: "Original", adjust: NO_ADJUST },
  { name: "Vivid", adjust: { brightness: 104, contrast: 112, saturation: 135, warmth: 0, blur: 0 } },
  { name: "Warm", adjust: { brightness: 104, contrast: 104, saturation: 110, warmth: 28, blur: 0 } },
  { name: "Cool", adjust: { brightness: 102, contrast: 106, saturation: 95, warmth: -28, blur: 0 } },
  { name: "Mono", adjust: { brightness: 104, contrast: 118, saturation: 0, warmth: 0, blur: 0 } },
  { name: "Faded", adjust: { brightness: 108, contrast: 84, saturation: 78, warmth: 8, blur: 0 } },
];

/** A colour laid over the picture: tint recolours it, overlay covers it, fade darkens one edge for text. */
export type MaskMode = "none" | "tint" | "overlay" | "fade";
export interface Mask {
  mode: MaskMode;
  color: string;
  strength: number; // 0 to 100
}

export interface TextLayer {
  id: string;
  type: "text";
  x: number; // centre, as a share of the width (0 to 1)
  y: number; // centre, as a share of the height
  text: string;
  font: string;
  size: number; // pixels at the final size
  bold: boolean;
  italic: boolean;
  upper: boolean;
  align: "left" | "center" | "right";
  color: string;
  box: string | null; // a colour block behind the words
  shadow: boolean;
}
export interface PictureLayer {
  id: string;
  type: "picture";
  x: number;
  y: number;
  asset: string; // a key in the editor's loaded pictures: "logo" or an upload
  scale: number; // width as a share of the canvas width
  color: string | null; // paint the whole picture one colour (a logo in white, say), or keep its own
  opacity: number; // 0 to 100
}
export interface ShapeLayer {
  id: string;
  type: "shape";
  x: number;
  y: number;
  shape: "rect" | "circle";
  w: number; // share of the width
  h: number; // share of the height
  color: string;
  opacity: number;
  round: number; // corner radius as a share of the shorter side (rectangles)
}
export type Layer = TextLayer | PictureLayer | ShapeLayer;

export interface EditorDoc {
  background: string; // shows where the picture doesn't reach, and is the whole image when there's no picture
  picture: string | null; // the key of the main picture in the loaded pictures, or none
  zoom: number; // 1 = the picture just covers the frame
  panX: number; // -1 to 1: which part of a picture wider than the frame shows
  panY: number;
  flip: boolean;
  adjust: Adjust;
  mask: Mask;
  layers: Layer[];
}

export type Assets = Record<string, HTMLImageElement>;
export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** How big the main picture is drawn so it covers the frame, and where, for the current zoom and pan. */
export function pictureBox(doc: EditorDoc, img: HTMLImageElement, W: number, H: number): Box {
  const scale = Math.max(W / img.naturalWidth, H / img.naturalHeight) * doc.zoom;
  const w = img.naturalWidth * scale;
  const h = img.naturalHeight * scale;
  return { x: (W - w) / 2 + doc.panX * ((w - W) / 2), y: (H - h) / 2 + doc.panY * ((h - H) / 2), w, h };
}

/** Paints the document. Returns where each layer ended up, so a click can find what it landed on. */
export function draw(ctx: CanvasRenderingContext2D, doc: EditorDoc, W: number, H: number, assets: Assets, selected: string | null = null) {
  const boxes = new Map<string, Box>();
  ctx.save();
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = doc.background;
  ctx.fillRect(0, 0, W, H);

  const img = doc.picture ? assets[doc.picture] : undefined;
  if (img) {
    const b = pictureBox(doc, img, W, H);
    const a = doc.adjust;
    ctx.save();
    // The browser's own filters do brightness, contrast, saturation and blur in one pass.
    ctx.filter = `brightness(${a.brightness}%) contrast(${a.contrast}%) saturate(${a.saturation}%) blur(${a.blur}px)`;
    if (doc.flip) {
      ctx.translate(W, 0);
      ctx.scale(-1, 1);
    }
    ctx.drawImage(img, doc.flip ? W - b.x - b.w : b.x, b.y, b.w, b.h);
    ctx.restore();
    if (a.warmth !== 0) {
      // Warmth: a soft orange (or blue) light over the picture.
      ctx.save();
      ctx.globalCompositeOperation = "soft-light";
      ctx.fillStyle = a.warmth > 0 ? `rgba(255, 140, 30, ${a.warmth / 60})` : `rgba(30, 120, 255, ${-a.warmth / 60})`;
      ctx.fillRect(0, 0, W, H);
      ctx.restore();
    }
  }
  drawMask(ctx, doc.mask, W, H);

  for (const layer of doc.layers) {
    ctx.save();
    if (layer.type === "text") boxes.set(layer.id, drawText(ctx, layer, W, H));
    else if (layer.type === "picture") {
      const pic = assets[layer.asset];
      if (pic) boxes.set(layer.id, drawPicture(ctx, layer, pic, W, H));
    } else boxes.set(layer.id, drawShape(ctx, layer, W, H));
    ctx.restore();
  }

  // The selected layer's outline: only on screen, never in the saved image (it's drawn without a selection).
  const box = selected ? boxes.get(selected) : undefined;
  if (box) {
    const unit = Math.max(W, H) / 400;
    ctx.strokeStyle = "#6D4AFF";
    ctx.lineWidth = 2 * unit;
    ctx.setLineDash([6 * unit, 4 * unit]);
    ctx.strokeRect(box.x - 4 * unit, box.y - 4 * unit, box.w + 8 * unit, box.h + 8 * unit);
  }
  ctx.restore();
  return boxes;
}

function drawMask(ctx: CanvasRenderingContext2D, mask: Mask, W: number, H: number) {
  if (mask.mode === "none" || mask.strength === 0) return;
  ctx.save();
  const alpha = mask.strength / 100;
  if (mask.mode === "fade") {
    // Clear at the top, the colour at the bottom: room for words that stay readable on any photo.
    const g = ctx.createLinearGradient(0, H * 0.3, 0, H);
    g.addColorStop(0, withAlpha(mask.color, 0));
    g.addColorStop(1, withAlpha(mask.color, alpha));
    ctx.fillStyle = g;
  } else {
    // Tint keeps the picture's light and shade but takes the colour's hue; overlay simply covers it.
    ctx.globalCompositeOperation = mask.mode === "tint" ? "color" : "source-over";
    ctx.fillStyle = withAlpha(mask.color, alpha);
  }
  ctx.fillRect(0, 0, W, H);
  ctx.restore();
}

export function fontOf(t: Pick<TextLayer, "bold" | "italic" | "size" | "font">) {
  return `${t.italic ? "italic " : ""}${t.bold ? 700 : 400} ${t.size}px "${t.font}", sans-serif`;
}

/** Splits the words into lines no wider than `max`, keeping the line breaks typed. */
function wrap(ctx: CanvasRenderingContext2D, text: string, max: number): string[] {
  const lines: string[] = [];
  for (const paragraph of text.split("\n")) {
    let line = "";
    for (const word of paragraph.split(" ")) {
      const next = line ? `${line} ${word}` : word;
      if (line && ctx.measureText(next).width > max) {
        lines.push(line);
        line = word;
      } else line = next;
    }
    lines.push(line);
  }
  return lines;
}

function drawText(ctx: CanvasRenderingContext2D, t: TextLayer, W: number, H: number): Box {
  ctx.font = fontOf(t);
  const lines = wrap(ctx, t.upper ? t.text.toUpperCase() : t.text, W * 0.9);
  const lineHeight = t.size * 1.15;
  const width = Math.max(1, ...lines.map((l) => ctx.measureText(l).width));
  const height = lines.length * lineHeight;
  const box = { x: t.x * W - width / 2, y: t.y * H - height / 2, w: width, h: height };
  if (t.box) {
    const pad = t.size * 0.35;
    ctx.fillStyle = t.box;
    roundRect(ctx, box.x - pad, box.y - pad * 0.6, width + pad * 2, height + pad * 1.2, t.size * 0.25);
    ctx.fill();
  }
  if (t.shadow) {
    ctx.shadowColor = "rgba(0, 0, 0, 0.45)";
    ctx.shadowBlur = t.size * 0.18;
    ctx.shadowOffsetY = t.size * 0.05;
  }
  ctx.fillStyle = t.color;
  ctx.textBaseline = "middle";
  ctx.textAlign = t.align;
  const left = t.align === "left" ? box.x : t.align === "right" ? box.x + width : box.x + width / 2;
  lines.forEach((line, i) => ctx.fillText(line, left, box.y + lineHeight * (i + 0.5)));
  return box;
}

/** A picture painted one colour, kept so it isn't made again on every frame. */
const painted = new WeakMap<HTMLImageElement, Map<string, HTMLCanvasElement>>();
function inColour(img: HTMLImageElement, color: string): HTMLCanvasElement {
  const byColour = painted.get(img) ?? new Map<string, HTMLCanvasElement>();
  painted.set(img, byColour);
  let canvas = byColour.get(color);
  if (!canvas) {
    canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const c = canvas.getContext("2d")!;
    c.drawImage(img, 0, 0);
    c.globalCompositeOperation = "source-in"; // keeps the picture's shape, swaps its colours for one
    c.fillStyle = color;
    c.fillRect(0, 0, canvas.width, canvas.height);
    byColour.set(color, canvas);
  }
  return canvas;
}

function drawPicture(ctx: CanvasRenderingContext2D, p: PictureLayer, img: HTMLImageElement, W: number, H: number): Box {
  const w = p.scale * W;
  const h = (w * img.naturalHeight) / img.naturalWidth;
  const box = { x: p.x * W - w / 2, y: p.y * H - h / 2, w, h };
  ctx.globalAlpha = p.opacity / 100;
  ctx.drawImage(p.color ? inColour(img, p.color) : img, box.x, box.y, w, h);
  return box;
}

function drawShape(ctx: CanvasRenderingContext2D, s: ShapeLayer, W: number, H: number): Box {
  const box = { x: s.x * W - (s.w * W) / 2, y: s.y * H - (s.h * H) / 2, w: s.w * W, h: s.h * H };
  ctx.globalAlpha = s.opacity / 100;
  ctx.fillStyle = s.color;
  if (s.shape === "circle") {
    ctx.beginPath();
    ctx.ellipse(box.x + box.w / 2, box.y + box.h / 2, box.w / 2, box.h / 2, 0, 0, Math.PI * 2);
  } else roundRect(ctx, box.x, box.y, box.w, box.h, s.round * Math.min(box.w, box.h));
  ctx.fill();
  return box;
}

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  const radius = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.arcTo(x + w, y, x + w, y + h, radius);
  ctx.arcTo(x + w, y + h, x, y + h, radius);
  ctx.arcTo(x, y + h, x, y, radius);
  ctx.arcTo(x, y, x + w, y, radius);
  ctx.closePath();
}

export function withAlpha(hex: string, alpha: number) {
  const n = parseInt(hex.replace("#", "").padEnd(6, "0").slice(0, 6), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

/**
 * The few colours that make up a picture (a logo, say), most used first. Near-white, near-black and see-through
 * pixels are skipped, since a logo's background is usually one of those.
 */
export function mainColours(img: HTMLImageElement, count = 4): string[] {
  const size = 64;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const c = canvas.getContext("2d", { willReadFrequently: true })!;
  c.drawImage(img, 0, 0, size, size);
  const data = c.getImageData(0, 0, size, size).data;
  const buckets = new Map<number, { n: number; r: number; g: number; b: number }>();
  for (let i = 0; i < data.length; i += 4) {
    const [r, g, b, a] = [data[i], data[i + 1], data[i + 2], data[i + 3]];
    if (a < 160 || Math.min(r, g, b) > 235 || Math.max(r, g, b) < 25) continue;
    const key = ((r >> 5) << 6) | ((g >> 5) << 3) | (b >> 5); // 8 shades per channel
    const bucket = buckets.get(key) ?? { n: 0, r: 0, g: 0, b: 0 };
    bucket.n += 1;
    bucket.r += r;
    bucket.g += g;
    bucket.b += b;
    buckets.set(key, bucket);
  }
  const picked: number[][] = [];
  for (const { n, r, g, b } of [...buckets.values()].sort((p, q) => q.n - p.n)) {
    const rgb = [r / n, g / n, b / n].map(Math.round);
    // Skip a colour too close to one already picked.
    if (picked.every((p) => Math.hypot(p[0] - rgb[0], p[1] - rgb[1], p[2] - rgb[2]) > 60)) picked.push(rgb);
    if (picked.length === count) break;
  }
  return picked.map((rgb) => `#${rgb.map((v) => v.toString(16).padStart(2, "0")).join("")}`);
}

/** Fonts offered in the editor after the brand's own: free Google Fonts that cover most looks. */
// The fonts the editor offers live in fontLibrary.ts, grouped by style.
export { FONTS } from "./fontLibrary";

const asked = new Map<string, Promise<void>>();
/** Loads a Google Font by name (once), so the canvas can draw with it. A name Google doesn't have falls back. */
export function loadFont(name: string): Promise<void> {
  if (!/^[A-Za-z0-9 ]{1,60}$/.test(name)) return Promise.resolve();
  let loading = asked.get(name);
  if (!loading) {
    loading = new Promise<void>((resolve) => {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = `https://fonts.googleapis.com/css2?family=${name.replace(/ /g, "+")}:ital,wght@0,400;0,700;1,400;1,700&display=swap`;
      link.onload = link.onerror = () => resolve();
      document.head.appendChild(link);
    }).then(() =>
      Promise.all([document.fonts.load(`400 48px "${name}"`), document.fonts.load(`700 48px "${name}"`)]).then(() => undefined, () => undefined)
    );
    asked.set(name, loading);
  }
  return loading;
}

/** Loads a brand kit's own font file from the API (once), under its family name. Call it before loadFont. */
export function loadFontFile(family: string, url: string): Promise<void> {
  let loading = asked.get(family);
  if (!loading) {
    loading = imageBlob(url)
      .then(async (blob) => {
        const face = new FontFace(family, await blob.arrayBuffer());
        await face.load();
        document.fonts.add(face);
      })
      .catch(() => undefined); // a missing file falls back to the next font, like an unknown Google name
    asked.set(family, loading);
  }
  return loading;
}

/** Adds a font file (TTF, OTF, WOFF) for this session; returns the name to pick it by. */
export async function addFontFile(file: File): Promise<string> {
  const name = file.name.replace(/\.(ttf|otf|woff2?)$/i, "").replace(/[^A-Za-z0-9 ]+/g, " ").trim().slice(0, 40) || "My font";
  const face = new FontFace(name, await file.arrayBuffer());
  await face.load();
  document.fonts.add(face);
  asked.set(name, Promise.resolve()); // never look for it on Google
  return name;
}
