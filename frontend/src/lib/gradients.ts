/** Gradient presets for post visuals (text is overlaid on top). */
export const GRADIENTS: { name: string; css: string; text: string }[] = [
  { name: "Grape pop", css: "linear-gradient(135deg,#6D4AFF 0%,#FF5FA2 60%,#FF8A3D 100%)", text: "#FFFFFF" },
  { name: "Acid", css: "linear-gradient(135deg,#C8F23A 0%,#3EC5FF 100%)", text: "#16122B" },
  { name: "Sunset", css: "linear-gradient(160deg,#FF8A3D 0%,#FF5FA2 55%,#6D4AFF 100%)", text: "#FFFFFF" },
  { name: "Midnight", css: "radial-gradient(circle at 20% 20%,#6D4AFF 0%,#16122B 65%)", text: "#C8F23A" },
  { name: "Bubblegum", css: "linear-gradient(135deg,#FFD6EA 0%,#FF5FA2 50%,#B05CFF 100%)", text: "#FFFFFF" },
  { name: "Ocean", css: "linear-gradient(135deg,#16122B 0%,#3EC5FF 100%)", text: "#FFFFFF" },
  { name: "Lime soda", css: "linear-gradient(200deg,#F6FDE0 0%,#C8F23A 45%,#3EC5FF 100%)", text: "#16122B" },
  { name: "Aura", css: "conic-gradient(from 210deg at 50% 50%,#FF5FA2,#6D4AFF,#3EC5FF,#C8F23A,#FF5FA2)", text: "#FFFFFF" },
];

export function gradientAt(i: number | undefined) {
  return GRADIENTS[(((i ?? 0) % GRADIENTS.length) + GRADIENTS.length) % GRADIENTS.length];
}
