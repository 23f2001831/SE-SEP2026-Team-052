/**
 * Drawing a post visual: a gradient (or an AI picture) with the headline on top, on a canvas the size the
 * channel uses. Pure drawing, no React, so the editor redraws on every change and saves the same pixels.
 */
import type { Channel } from "./api";

export type Align = "left" | "center";
export type Place = "top" | "middle" | "bottom";

export interface VisualSpec {
  from: string; // gradient start colour, #rrggbb
  to: string; // gradient end colour
  angle: number; // degrees, 0 = left to right
  picture: HTMLImageElement | null; // an AI background instead of the gradient
  shade: number; // 0..0.8: how much the picture is darkened, so the text stays readable
  headline: string;
  subline: string;
  textColor: string;
  size: number; // 0.7..1.4, scales the headline
  align: Align;
  place: Place;
}

/** Pixel size per channel: Instagram is square, the others use the 1.91:1 link-preview shape. */
export function canvasSize(channel: Channel): { width: number; height: number } {
  return channel === "instagram" ? { width: 1080, height: 1080 } : { width: 1200, height: 628 };
}

/** Starting gradients: the brand kit's colours first (in pairs), then a few that suit most brands. */
export function presets(palette: string[] = []): [string, string][] {
  const hex = palette.filter((c) => /^#[0-9a-f]{6}$/i.test(c));
  const brand: [string, string][] = [];
  for (let i = 0; i + 1 < hex.length && brand.length < 3; i++) brand.push([hex[i], hex[i + 1]]);
  return [
    ...brand,
    ["#ff7a59", "#ffd166"],
    ["#6c5ce7", "#00cec9"],
    ["#f72585", "#7209b7"],
    ["#06d6a0", "#118ab2"],
    ["#0f172a", "#475569"],
  ];
}

const DISPLAY_FONT = '"Space Grotesk", system-ui, sans-serif';
const BODY_FONT = '"Plus Jakarta Sans", system-ui, sans-serif';

export function draw(canvas: HTMLCanvasElement, spec: VisualSpec) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const { width: w, height: h } = canvas;
  ctx.clearRect(0, 0, w, h);

  if (spec.picture) {
    cover(ctx, spec.picture, w, h);
    ctx.fillStyle = `rgba(0, 0, 0, ${spec.shade})`;
    ctx.fillRect(0, 0, w, h);
  } else {
    const rad = (spec.angle * Math.PI) / 180;
    const dx = (Math.cos(rad) * w) / 2;
    const dy = (Math.sin(rad) * h) / 2;
    const g = ctx.createLinearGradient(w / 2 - dx, h / 2 - dy, w / 2 + dx, h / 2 + dy);
    g.addColorStop(0, spec.from);
    g.addColorStop(1, spec.to);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
  }

  const pad = Math.round(w * 0.08);
  const maxWidth = w - pad * 2;
  const headSize = Math.round((w > h ? 64 : 84) * spec.size);
  const subSize = Math.round(headSize * 0.42);
  ctx.font = `700 ${headSize}px ${DISPLAY_FONT}`;
  const head = wrap(ctx, spec.headline.trim(), maxWidth).slice(0, 5);
  ctx.font = `500 ${subSize}px ${BODY_FONT}`;
  const sub = wrap(ctx, spec.subline.trim(), maxWidth).slice(0, 3);

  const headLine = headSize * 1.12;
  const subLine = subSize * 1.35;
  const gap = head.length && sub.length ? headSize * 0.45 : 0;
  const block = head.length * headLine + gap + sub.length * subLine;
  let y = spec.place === "top" ? pad : spec.place === "bottom" ? h - pad - block : (h - block) / 2;
  const x = spec.align === "center" ? w / 2 : pad;

  ctx.textAlign = spec.align;
  ctx.textBaseline = "top";
  ctx.fillStyle = spec.textColor;
  ctx.shadowColor = "rgba(0, 0, 0, 0.25)";
  ctx.shadowBlur = Math.round(headSize * 0.25);
  ctx.font = `700 ${headSize}px ${DISPLAY_FONT}`;
  for (const line of head) {
    ctx.fillText(line, x, y);
    y += headLine;
  }
  y += gap;
  ctx.font = `500 ${subSize}px ${BODY_FONT}`;
  for (const line of sub) {
    ctx.fillText(line, x, y);
    y += subLine;
  }
  ctx.shadowBlur = 0;
}

/** Lines that fit maxWidth, breaking at spaces (and inside a word only when one word is wider than a line). */
function wrap(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string[] {
  const lines: string[] = [];
  for (const para of text.split("\n")) {
    let line = "";
    for (const word of para.split(/\s+/).filter(Boolean)) {
      const next = line ? `${line} ${word}` : word;
      if (ctx.measureText(next).width <= maxWidth) {
        line = next;
        continue;
      }
      if (line) lines.push(line);
      line = word;
      while (ctx.measureText(line).width > maxWidth && line.length > 1) {
        let cut = line.length - 1;
        while (cut > 1 && ctx.measureText(line.slice(0, cut)).width > maxWidth) cut--;
        lines.push(line.slice(0, cut));
        line = line.slice(cut);
      }
    }
    if (line) lines.push(line);
  }
  return lines;
}

/** Draw the picture to fill the canvas, cropping the overflow (like CSS object-fit: cover). */
function cover(ctx: CanvasRenderingContext2D, img: HTMLImageElement, w: number, h: number) {
  const scale = Math.max(w / img.naturalWidth, h / img.naturalHeight);
  const sw = w / scale;
  const sh = h / scale;
  ctx.drawImage(img, (img.naturalWidth - sw) / 2, (img.naturalHeight - sh) / 2, sw, sh, 0, 0, w, h);
}

export function loadImage(blob: Blob): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("That picture couldn't be opened"));
    };
    img.src = url;
  });
}

export function toPng(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("The picture couldn't be saved"))), "image/png")
  );
}
