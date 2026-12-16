/**
 * Demo mode's stand-in for the AI image services: a simple scene drawn as an SVG from the description,
 * the style and the brand colours, so the image box can be tried with no keys and no network. A change
 * that names a colour ("make the background blue") repaints the sky; any other change reshuffles the shapes.
 */

const NAMED: Record<string, string> = {
  blue: "#3E8BFF", red: "#FF4B4B", green: "#2EC27E", purple: "#6D4AFF", pink: "#FF4FA3",
  orange: "#FF8A3D", yellow: "#FFD23F", black: "#16122B", white: "#F6F4FF", teal: "#1D9E75",
};

function hash(text: string): number {
  let h = 2166136261;
  for (const ch of text) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return h >>> 0;
}

/** A small seeded random generator, so the same prompt draws the same picture. */
function random(seed: number) {
  let s = seed || 1;
  return () => ((s = Math.imul(s ^ (s >>> 15), 2246822507) >>> 0), (s % 10000) / 10000);
}

export function demoPicture(prompt: string, changes: string[], palette: string[], width: number, height: number): string {
  const colours = [...palette, "#6D4AFF", "#FF4FA3", "#FFD23F", "#4FC3FF"];
  let sky = colours[0];
  for (const change of changes) {
    const named = Object.keys(NAMED).find((name) => change.toLowerCase().includes(name));
    if (named) sky = NAMED[named];
  }
  const rnd = random(hash(prompt + changes.filter((c) => !Object.keys(NAMED).some((n) => c.toLowerCase().includes(n))).join("|")));
  const flat = /illustration|minimal/.test(prompt);
  const shapes: string[] = [];
  const sunX = width * (0.2 + rnd() * 0.6);
  shapes.push(`<circle cx="${sunX}" cy="${height * 0.32}" r="${height * 0.13}" fill="${colours[2]}"/>`);
  for (let i = 0; i < 3; i++) {
    const y = height * (0.55 + i * 0.12);
    const bump = height * (0.08 + rnd() * 0.1);
    shapes.push(
      `<path d="M0 ${y} C ${width * 0.3} ${y - bump}, ${width * 0.6} ${y + bump}, ${width} ${y - bump / 2} L ${width} ${height} L 0 ${height} Z" ` +
        `fill="${colours[(i + 1) % colours.length]}" opacity="${0.55 + i * 0.15}"/>`
    );
  }
  for (let i = 0; i < 6; i++) {
    shapes.push(
      `<circle cx="${rnd() * width}" cy="${rnd() * height * 0.5}" r="${4 + rnd() * 10}" fill="#ffffff" opacity="${0.35 + rnd() * 0.4}"/>`
    );
  }
  const glow = flat ? "" : `<radialGradient id="g"><stop offset="0" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>`;
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">` +
    `<defs>${glow}</defs><rect width="100%" height="100%" fill="${sky}"/>${shapes.join("")}` +
    (flat ? "" : `<rect width="100%" height="100%" fill="url(#g)"/>`) +
    `</svg>`
  );
}
