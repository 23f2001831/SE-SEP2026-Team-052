/**
 * Drawing post images in the browser: gradients from the brand colours, and templates that put real text
 * (never AI-drawn letters) and the brand's logo, exactly as uploaded, over a gradient or an AI picture.
 * The finished canvas is sent to the API as a PNG, with the settings it was drawn from.
 */
import type { Channel } from "./api";

/** The size each channel's image is drawn at (the same as the API's POST_SIZES). */
export const POST_SIZES: Record<Channel, [number, number]> = {
  linkedin: [1200, 627],
  facebook: [1200, 630],
  instagram: [1080, 1080],
  blog: [1600, 900],
  bluesky: [1200, 675],
};

export type GradientStyle = "linear" | "radial" | "mesh";
export interface GradientSpec {
  style: GradientStyle;
  colors: [string, string, string];
  angle: number; // degrees, for "linear"
}

export type Layout = "headline" | "stat" | "offer" | "quote";
export interface TemplateSpec {
  layout: Layout;
  headline: string;
  sub: string;
  cta: string;
  background: "gradient" | "image";
  gradient: GradientSpec;
  imageId: string | null; // the AI image used as the background
  brand: string;
  logo: boolean;
}

/** Ready-made colour sets; the first comes from the brand kit's palette. */
export function gradientPresets(palette: string[]): Record<string, [string, string, string]> {
  const brand = [...palette, "#6D4AFF", "#FF4FA3", "#FF8A3D"].slice(0, 3) as [string, string, string];
  return {
    brand,
    sunset: ["#7F77DD", "#D4537E", "#EF9F27"],
    ocean: ["#042C53", "#185FA5", "#1D9E75"],
    midnight: ["#16122B", "#3C3489", "#6D4AFF"],
    candy: ["#FF4FA3", "#FFB3D9", "#4FC3FF"],
  };
}

export function drawGradient(ctx: CanvasRenderingContext2D, w: number, h: number, g: GradientSpec) {
  const [a, b, c] = g.colors;
  if (g.style === "radial") {
    const fill = ctx.createRadialGradient(w * 0.3, h * 0.3, 0, w * 0.5, h * 0.5, Math.max(w, h) * 0.8);
    fill.addColorStop(0, a);
    fill.addColorStop(0.55, b);
    fill.addColorStop(1, c);
    ctx.fillStyle = fill;
    ctx.fillRect(0, 0, w, h);
    return;
  }
  if (g.style === "mesh") {
    // A dark base with three soft colour blobs, like a mesh gradient.
    ctx.fillStyle = c;
    ctx.fillRect(0, 0, w, h);
    const blobs: [number, number, string][] = [[0.2, 0.25, a], [0.85, 0.35, b], [0.5, 0.95, a]];
    for (const [x, y, colour] of blobs) {
      const r = Math.max(w, h) * 0.6;
      const blob = ctx.createRadialGradient(w * x, h * y, 0, w * x, h * y, r);
      blob.addColorStop(0, colour);
      blob.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = blob;
      ctx.fillRect(0, 0, w, h);
    }
    return;
  }
  // Linear: a line through the centre at the angle, long enough to reach the corners.
  const rad = (g.angle * Math.PI) / 180;
  const half = (Math.abs(w * Math.cos(rad)) + Math.abs(h * Math.sin(rad))) / 2;
  const [cx, cy, dx, dy] = [w / 2, h / 2, Math.cos(rad) * half, Math.sin(rad) * half];
  const fill = ctx.createLinearGradient(cx - dx, cy - dy, cx + dx, cy + dy);
  fill.addColorStop(0, a);
  fill.addColorStop(0.5, b);
  fill.addColorStop(1, c);
  ctx.fillStyle = fill;
  ctx.fillRect(0, 0, w, h);
}

/** Draw ``img`` filling the canvas, cropped from its middle (like CSS object-fit: cover). */
function cover(ctx: CanvasRenderingContext2D, img: HTMLImageElement, w: number, h: number) {
  const scale = Math.max(w / img.width, h / img.height);
  const [iw, ih] = [img.width * scale, img.height * scale];
  ctx.drawImage(img, (w - iw) / 2, (h - ih) / 2, iw, ih);
}

const FONT = '"Space Grotesk", system-ui, sans-serif';

/** Split ``text`` into lines no wider than ``max`` at the current font. */
function lines(ctx: CanvasRenderingContext2D, text: string, max: number): string[] {
  const out: string[] = [];
  let line = "";
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const next = line ? `${line} ${word}` : word;
    if (ctx.measureText(next).width > max && line) {
      out.push(line);
      line = word;
    } else line = next;
  }
  if (line) out.push(line);
  return out;
}

/** The biggest font size (down to ``min``) at which ``text`` fits in ``maxLines`` lines of ``width``. */
function fit(ctx: CanvasRenderingContext2D, text: string, width: number, start: number, min: number, maxLines: number, weight = 700) {
  let size = start;
  for (; size > min; size -= 4) {
    ctx.font = `${weight} ${size}px ${FONT}`;
    if (lines(ctx, text, width).length <= maxLines) break;
  }
  ctx.font = `${weight} ${size}px ${FONT}`;
  return { size, rows: lines(ctx, text, width) };
}

function pill(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, size: number, align: "left" | "center") {
  ctx.font = `700 ${size}px ${FONT}`;
  const pad = size * 0.8;
  const tw = ctx.measureText(text).width;
  const [bw, bh] = [tw + pad * 2, size * 2.1];
  const left = align === "center" ? x - bw / 2 : x;
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.roundRect(left, y, bw, bh, bh / 2);
  ctx.fill();
  ctx.fillStyle = "#16122B";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, left + bw / 2, y + bh / 2 + 1);
}

/** A template: the background, a readable shade over a picture, the text in the layout, and the logo. */
export function drawTemplate(
  ctx: CanvasRenderingContext2D, w: number, h: number, t: TemplateSpec,
  picture: HTMLImageElement | null, logo: HTMLImageElement | null
) {
  if (t.background === "image" && picture) {
    cover(ctx, picture, w, h);
    const shade = ctx.createLinearGradient(0, 0, 0, h);
    shade.addColorStop(0, "rgba(10,8,25,0.25)");
    shade.addColorStop(1, "rgba(10,8,25,0.75)");
    ctx.fillStyle = shade;
    ctx.fillRect(0, 0, w, h);
  } else drawGradient(ctx, w, h, t.gradient);

  const unit = Math.min(w, h) / 20; // everything is sized from the short side, so every channel looks alike
  const margin = unit * 2;
  const width = w - margin * 2;
  ctx.fillStyle = "#ffffff";
  ctx.textBaseline = "alphabetic";

  if (t.layout === "offer") {
    // Left-aligned: a small brand line on top, the headline, the line under it, the CTA.
    ctx.textAlign = "left";
    ctx.font = `600 ${unit * 0.8}px ${FONT}`;
    ctx.globalAlpha = 0.85;
    ctx.fillText(t.brand.toUpperCase(), margin, margin + unit);
    ctx.globalAlpha = 1;
    // Measure the whole block first, then stand it on the bottom margin, so nothing overlaps.
    const { size, rows } = fit(ctx, t.headline, width * 0.8, unit * 2.6, unit * 1.2, 3);
    ctx.font = `500 ${unit * 0.95}px ${FONT}`;
    const subRows = t.sub ? lines(ctx, t.sub, width * 0.75).slice(0, 2) : [];
    const ctaHeight = t.cta ? unit * 0.9 + unit * 0.85 * 2.1 : 0;
    const total = rows.length * size * 1.1 + subRows.length * unit * 1.4 + ctaHeight;
    let y = Math.max(margin + unit * 1.5, h - margin - total);
    ctx.font = `700 ${size}px ${FONT}`;
    rows.forEach((row) => ctx.fillText(row, margin, (y += size * 1.1)));
    ctx.font = `500 ${unit * 0.95}px ${FONT}`;
    subRows.forEach((row) => ctx.fillText(row, margin, (y += unit * 1.4)));
    if (t.cta) pill(ctx, t.cta, margin, y + unit * 0.9, unit * 0.85, "left");
  } else {
    ctx.textAlign = "center";
    const big = t.layout === "stat" ? (t.headline.match(/[\d.,]+%?\s*\w*/)?.[0] ?? t.headline) : t.headline;
    const text = t.layout === "quote" ? `“${big}”` : big;
    const start = t.layout === "stat" ? unit * 5 : unit * 2.4;
    const { size, rows } = fit(ctx, text, width, start, unit * 1.1, t.layout === "stat" ? 1 : 3, t.layout === "quote" ? 600 : 700);
    const sub = t.layout === "quote" ? `— ${t.brand}` : t.sub;
    const block = rows.length * size * 1.1 + (sub ? unit * 1.6 : 0) + (t.cta && t.layout !== "quote" ? unit * 2.6 : 0);
    let y = (h - block) / 2;
    rows.forEach((row) => ctx.fillText(row, w / 2, (y += size * 1.1)));
    if (sub) {
      ctx.font = `500 ${unit * 0.95}px ${FONT}`;
      ctx.fillText(lines(ctx, sub, width)[0] ?? "", w / 2, (y += unit * 1.6));
    }
    if (t.cta && t.layout !== "quote") pill(ctx, t.cta, w / 2, y + unit * 0.9, unit * 0.85, "center");
  }

  // The logo, exactly as uploaded, in the corner; without one, the brand's name.
  if (t.logo && logo) {
    const box = unit * 3.2;
    const s = Math.min(box / logo.width, (box * 0.6) / logo.height);
    ctx.drawImage(logo, w - margin - logo.width * s, h - margin * 0.7 - logo.height * s, logo.width * s, logo.height * s);
  } else if (t.logo && t.brand) {
    ctx.textAlign = "right";
    ctx.font = `700 ${unit * 0.8}px ${FONT}`;
    ctx.fillStyle = "#ffffff";
    ctx.fillText(t.brand, w - margin, h - margin * 0.7);
  }
}

export function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("The image couldn't be loaded"));
    img.src = src;
  });
}

export function canvasPng(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("The image couldn't be made"))), "image/png")
  );
}
