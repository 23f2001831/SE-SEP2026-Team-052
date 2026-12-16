import type { Channel } from "./api";

export interface VisualConfig {
  colorA: string;
  colorB: string;
  angle: number;
  headline: string;
  subline: string;
  textColor: string;
  align: "left" | "center";
  place: "top" | "middle" | "bottom";
  darken: number;
  backgroundDataUrl?: string | null;
}

export function channelDimensions(channel: Channel): { width: number; height: number } {
  return channel === "instagram" ? { width: 1080, height: 1080 } : { width: 1200, height: 628 };
}

function wrapLines(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const lines: string[] = [];
  let current = words[0];
  for (let i = 1; i < words.length; i++) {
    const candidate = `${current} ${words[i]}`;
    if (ctx.measureText(candidate).width <= maxWidth) {
      current = candidate;
    } else {
      lines.push(current);
      current = words[i];
    }
  }
  lines.push(current);
  return lines;
}

export async function renderVisualToCanvas(
  canvas: HTMLCanvasElement,
  channel: Channel,
  cfg: VisualConfig
): Promise<void> {
  const { width, height } = channelDimensions(channel);
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  // Gradient background
  const rad = (cfg.angle * Math.PI) / 180;
  const dx = Math.cos(rad) * (width / 2);
  const dy = Math.sin(rad) * (height / 2);
  const grad = ctx.createLinearGradient(width / 2 - dx, height / 2 - dy, width / 2 + dx, height / 2 + dy);
  grad.addColorStop(0, cfg.colorA);
  grad.addColorStop(1, cfg.colorB);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, width, height);

  if (cfg.backgroundDataUrl) {
    await new Promise<void>((resolve) => {
      const img = new Image();
      img.onload = () => {
        const scale = Math.max(width / img.width, height / img.height);
        const dw = img.width * scale;
        const dh = img.height * scale;
        ctx.drawImage(img, (width - dw) / 2, (height - dh) / 2, dw, dh);
        resolve();
      };
      img.onerror = () => resolve();
      img.src = cfg.backgroundDataUrl!;
    });
  }

  if (cfg.darken > 0) {
    ctx.fillStyle = `rgba(9, 9, 14, ${Math.min(0.8, cfg.darken / 100)})`;
    ctx.fillRect(0, 0, width, height);
  }

  // Subtle decorative glow
  ctx.save();
  ctx.fillStyle = "rgba(255,255,255,0.08)";
  ctx.beginPath();
  ctx.arc(width * 0.85, height * 0.18, Math.min(width, height) * 0.24, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  const pad = Math.round(width * 0.08);
  const maxW = width - pad * 2;
  const headSize = channel === "instagram" ? 72 : 58;
  const subSize = channel === "instagram" ? 34 : 28;

  ctx.textAlign = cfg.align;
  ctx.fillStyle = cfg.textColor;

  ctx.font = `800 ${headSize}px system-ui, -apple-system, sans-serif`;
  const headLines = wrapLines(ctx, cfg.headline, maxW);
  ctx.font = `600 ${subSize}px system-ui, -apple-system, sans-serif`;
  const subLines = wrapLines(ctx, cfg.subline, maxW);

  const headStep = headSize * 1.18;
  const subStep = subSize * 1.3;
  const totalH = headLines.length * headStep + (subLines.length ? 22 + subLines.length * subStep : 0);

  let y = pad + headSize;
  if (cfg.place === "middle") {
    y = Math.max(pad + headSize, (height - totalH) / 2 + headSize * 0.85);
  } else if (cfg.place === "bottom") {
    y = Math.max(pad + headSize, height - pad - totalH + headSize * 0.85);
  }

  const x = cfg.align === "center" ? width / 2 : pad;
  ctx.font = `800 ${headSize}px system-ui, -apple-system, sans-serif`;
  for (const line of headLines) {
    ctx.fillText(line, x, y);
    y += headStep;
  }

  if (subLines.length) {
    y += 14;
    ctx.globalAlpha = 0.9;
    ctx.font = `600 ${subSize}px system-ui, -apple-system, sans-serif`;
    for (const line of subLines) {
      ctx.fillText(line, x, y);
      y += subStep;
    }
    ctx.globalAlpha = 1;
  }
}

export async function canvasToPngBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error("Could not export PNG from canvas"));
    }, "image/png");
  });
}
