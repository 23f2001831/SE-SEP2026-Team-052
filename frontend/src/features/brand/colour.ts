/** Colour sums for the Brand page: which text colour reads on a swatch, and how well (WCAG contrast). */

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Contrast between two colours, from 1 (the same) to 21 (black on white). */
export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** White or black, whichever reads better on this colour, and how well. 4.5 or more passes for body text. */
export function textOn(hex: string): { ink: "#FFFFFF" | "#000000"; ratio: number } {
  const white = contrast(hex, "#FFFFFF");
  const black = contrast(hex, "#000000");
  return white >= black ? { ink: "#FFFFFF", ratio: white } : { ink: "#000000", ratio: black };
}

/** "#6d4aff" or "6D4AFF" → "#6D4AFF"; anything else → null. */
export function cleanHex(value: string): string | null {
  const v = value.trim().replace(/^#?/, "#").toUpperCase();
  return /^#[0-9A-F]{6}$/.test(v) ? v : null;
}
