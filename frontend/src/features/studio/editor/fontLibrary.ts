/**
 * The font library: popular Google Fonts that brands use now, grouped by style. The Brand page browses it;
 * the image editor lists it. All are free to use (SIL Open Font License or Apache).
 */
export interface FontStyle {
  id: string;
  label: string;
  hint: string;
  fonts: string[];
}

export const FONT_LIBRARY: FontStyle[] = [
  {
    id: "modern",
    label: "Modern sans",
    hint: "Clean and current: apps, startups, most social posts",
    fonts: [
      "Inter", "Plus Jakarta Sans", "Manrope", "DM Sans", "Outfit", "Sora", "Figtree", "Onest", "Geist",
      "Urbanist", "Lexend", "Albert Sans", "Poppins", "Montserrat", "Work Sans", "Rubik", "Nunito Sans", "Red Hat Display",
    ],
  },
  {
    id: "grotesk",
    label: "Grotesk",
    hint: "Sharp, a little quirky: tech, fashion, editorial",
    fonts: [
      "Space Grotesk", "Bricolage Grotesque", "Instrument Sans", "Hanken Grotesk", "Schibsted Grotesk",
      "Familjen Grotesk", "Darker Grotesque", "Host Grotesk", "Funnel Display", "Archivo", "Syne", "Unbounded",
    ],
  },
  {
    id: "serif",
    label: "Serif",
    hint: "Trusted and elegant: luxury, food, long reads",
    fonts: [
      "Instrument Serif", "Fraunces", "Playfair Display", "DM Serif Display", "Young Serif", "Newsreader",
      "Gloock", "Bodoni Moda", "Cormorant Garamond", "EB Garamond", "Lora", "Libre Caslon Text", "Source Serif 4",
    ],
  },
  {
    id: "display",
    label: "Bold display",
    hint: "Loud headlines: sales, events, sport",
    fonts: [
      "Bebas Neue", "Anton", "Oswald", "Archivo Black", "Big Shoulders Display", "Dela Gothic One",
      "Bowlby One", "Bungee", "Abril Fatface", "Shrikhand", "Righteous", "Rubik Mono One",
    ],
  },
  {
    id: "hand",
    label: "Handwritten",
    hint: "Personal and warm: small brands, cafés, notes",
    fonts: ["Caveat", "Pacifico", "Dancing Script", "Permanent Marker", "Kalam", "Satisfy", "Sacramento", "Great Vibes", "Gochi Hand", "Shadows Into Light"],
  },
  {
    id: "mono",
    label: "Mono",
    hint: "Techy and precise: developer tools, numbers",
    fonts: ["JetBrains Mono", "Space Mono", "IBM Plex Mono", "DM Mono", "Geist Mono", "Fira Code"],
  },
];

/** Every library font, in library order. */
export const FONTS = FONT_LIBRARY.flatMap((s) => s.fonts);

/** The style a font belongs to, for showing it in its group. */
export const styleOf = (name: string) => FONT_LIBRARY.find((s) => s.fonts.includes(name));

const previewed = new Set<string>();
/**
 * Loads just enough of a font to draw `text` in it (Google sends only those letters), for previews in a list.
 * The full font is loaded with loadFont once it's picked.
 */
export function previewFont(name: string, text: string) {
  const key = `${name}|${text}`;
  if (previewed.has(key) || !/^[A-Za-z0-9 ]{1,60}$/.test(name)) return;
  previewed.add(key);
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = `https://fonts.googleapis.com/css2?family=${name.replace(/ /g, "+")}&text=${encodeURIComponent(text)}&display=swap`;
  document.head.appendChild(link);
}
